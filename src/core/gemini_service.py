from __future__ import annotations

import google.generativeai as genai
from google.generativeai import ChatSession, GenerativeModel
import discord
from discord import User, Member

import asyncio
import functools
from typing import AsyncGenerator, Generator, Optional, Callable, Coroutine

from src.data.api import *
from src.utils import Logger
from src.core.services import spread_manager

class GeminiService:
    """
    A service class to handle interactions with Google Gemini AI API.
    Supports chat history per user and exponential backoff for error handling.
    """
    model: GenerativeModel
    chat_sessions: dict[str, ChatSession]
    api_key: str | None
    # Gemini tools
    tools: list[Callable | Coroutine]
    tools_dict: dict[str, Callable | Coroutine]
    
    def __init__(self):
        # Initialize the API configuration
        if IS_CLOUD:
            self.api_key = GEMINI_API_KEY
        else:
            Logger.info("Not on cloud, use local key")
            self.api_key = GEMINI_API_LOCAL_KEY
        
        if not self.api_key:
            Logger.warning("Gemini API Key is missing. AI features will be disabled.")
            return

        # Tools
        self.tools = []
        self.tools_dict = {}
        self.get_tools()

        instruction: str = f"""
        You are a helpful discord assistent and also a family assistent. You won't make reponses that are too long. 
        When detected Mandirin, please use Traditional Chinese to respond
        """ 
        
        try:
            genai.configure(api_key=self.api_key)
            
            # Use 'gemini-2.5-flash-preview-09-2025' for fast and cost-effective responses
            #model_tp = 'gemini-2.5-flash-preview-09-2025'
            model_name = "gemini-3.7-flash"
            
            # Setting up generation config for better stability
            generation_config = {
                "temperature": 0.9,
                "top_p": 1,
                "top_k": 1,
                "max_output_tokens": 2048,
            }
            
            self.model = genai.GenerativeModel(
                model_name=model_name,
                generation_config=generation_config,
                system_instruction=instruction,
                tools=self.tools
            )
            
            Logger.info(f"Gemini model [{model_name}] instance created successfully.")
            
            # Dictionary to store chat sessions: {user_id: chat_session_object}
            self.chat_sessions = {}
        except Exception as e:
            Logger.error(f"Failed to initialize Gemini SDK: {e}")
            self.model = None

    def get_tools(self):
        from src.core.gemini_tools import __all__

        self.tools = __all__
        for tool in self.tools:
            self.tools_dict[tool.__name__] = tool

    def get_chat_session(self, user: User | Member) -> ChatSession:
        if hasattr(user, "id"):
            # Initialize or retrieve the chat session for this specific user
            user_id = str(user.id)
            user_name = str(user.display_name)
        else:
            user_id = str(user)
            user_name = str(user)
        if user_id not in self.chat_sessions:
            Logger.info(f"New chat session: {user_id}")
            # You can add a system instruction here if needed via 'history' or model init
            self.chat_sessions[user_id] = self.model.start_chat(
                history=[
                    {"role": "user", "parts": [f"Hello, you can call me {user_name}."]},
                    {"role": "model", "parts": [f"Greetings, {user_name}! How can I assist you today?"]}
                ]
            )
        return self.chat_sessions[user_id]
    
    async def get_response(self, user: User | Member, prompt: str) -> str:
        """
        Retrieves a response from Gemini, maintaining a unique chat session per user.
        """
        if not self.model:
            return "❌ AI Service is not initialized. Please check API Key."
        
        # Initialize or retrieve the chat session for this specific user
        chat = self.get_chat_session(user)
        chat.enable_automatic_function_calling = True
        
        # Retry logic: Exponential Backoff (1s, 2s, 4s...)
        max_retries = 5
        for attempt in range(max_retries):
            try:
                # Use the default event loop to run the blocking SDK call in a separate thread
                loop = asyncio.get_event_loop()
                
                # Using functools.partial to ensure arguments are passed correctly to the executor
                send_func = functools.partial(chat.send_message, prompt)
                
                # Executing the synchronous SDK call without blocking the Discord heart-beat
                response = await loop.run_in_executor(None, send_func)

                fn_call = response.candidates[0].content.parts[0].function_call
                if fn_call:
                    Logger.info(f"Gemini required function: {fn_call.name}")
                    Logger.info(f"Gemini passed arguments: {fn_call.args}")
                
                if response and response.text:
                    return response.text
                else:
                    return "❌ AI returned an empty response."
                
            except Exception as e:
                # Handle specific error cases (like safety filters or API limits)
                error_msg = str(e)
                if "429" in error_msg:
                    error_msg = "\n" + error_msg
                wait_time = 2 ** attempt
                retry_delay = 20
                rate_limited = False

                Logger.warning(f"Gemini API Error: {e.__class__.__name__}")
                Logger.warning(f"Gemini API Error (Attempt {attempt+1}/{max_retries}): {error_msg}")
                
                # Check for common status codes in the error string
                if "404" in error_msg:
                    return f"❌ Model not found (404). Please verify the model name '{self.model.model_name}'."
                if "429" in error_msg:
                    Logger.warning(f"Rate limit hit. Retrying in {wait_time}s...")
                    rate_limited = True
                if "403" in error_msg:
                    return "❌ Permission denied (403). Your API Key might not have access to this model."

                if attempt == max_retries - 1:
                    Logger.warning(f"Gemini API failed after {max_retries} attempts. Final Error: {e}")
                    return "❌ The AI is currently overwhelmed or unavailable. Please try again later."
                
                await asyncio.sleep(wait_time)
                if rate_limited:
                    await asyncio.sleep(retry_delay)

        return "❌ Unexpected error occurred in Gemini Service."

    async def process_func_tool(self, name: str, args: list | tuple):
        func = self.tools_dict.get(name)
        if func:
            if isinstance(func, Coroutine):
                Logger.info(f"Processing CORO tool '{name}'")
                return await func(*args)
            else:
                Logger.info(f"Processing tool '{name}'")
                return func(*args)
        Logger.warning(f"Tool named '{name}' not found")
        return None

    async def get_streaming_response(self, user: User | Member, prompt: str,
                                     attachment: Optional[discord.Attachment] = None) -> AsyncGenerator[str, None]:
        """
        Yields chunks of text as they are generated by the AI.
        """
        if not self.model:
            yield "❌ AI Service is offline."
            return

        # Contents to be prepared (Gemini supports mixed text and images)
        content = [prompt]
        
        # If there are attached images, download them and convert them to bytes before adding content.
        has_image = False
        if attachment and any(attachment.filename.lower().endswith(ext) for ext in ['png', 'jpg', 'jpeg', 'webp']):
            image_data = await attachment.read()
            content.append({
                "mime_type": attachment.content_type,
                "data": image_data
            })
            has_image = True
        
        # Note: It is generally not recommended to use chat_session.history for conversations containing images,
        # because images in the history will quickly consume tokens. Use generate_content directly.
        if has_image:
            Logger.info("Image detected, generate content directly")
            def generate_func():
               # Use generate_content to support multimodal input
               return self.model.generate_content(content, stream=True)
        else:
            Logger.info("No image detected, use chat session")
            # Initialize or retrieve the chat session for this specific user
            chat = self.get_chat_session(user)
            chat.enable_automatic_function_calling = False
            generate_func = functools.partial(chat.send_message, prompt, stream=True)
        
        try:
            # We use stream=True to get chunks
            # Since SDK is sync, we run the iterator in a thread-safe way
            loop = asyncio.get_event_loop()
            
            # This is a bit tricky: the iterator itself is blocking
            # We wrap the generation in a partial for the executor
            response = await loop.run_in_executor(None, generate_func)
            
            full_text = ""
            for chunk in response:
                fn_call = chunk.candidates[0].content.parts[0].function_call
                if fn_call:
                    Logger.info(f"Gemini required function: {fn_call.name}")
                    Logger.info(f"Gemini passed arguments: {fn_call.args}")
                    await self.process_func_tool(fn_call.name, fn_call.args)
                elif chunk.text:
                    full_text += chunk.text
                    yield full_text # Yield the current accumulated text
                    
        except Exception as e:
            # Handle specific error cases (like safety filters or API limits)
            error_msg = str(e)
            if hasattr(user, "id"):
                user_id = str(user.id)
            else:
                user_id = str(user)
            Logger.warning(f"Streaming Error for user {user_id}: {"\n" if "429" in error_msg else ""}{error_msg}")
            
            # Check for common status codes in the error string
            if "404" in error_msg:
                yield f"❌ Model not found (404). Please verify the model name '{self.model.model_name}'."
            elif "429" in error_msg:
                yield f"Rate limit hit (429). Please wait and retry..."
            elif "403" in error_msg:
                yield "❌ Permission denied (403). Your API Key might not have access to this model."
            else:
                yield f"❌ Error: {str(e)}"
    
    def clear_session(self, user_id: str):
        """Reset the conversation history for a specific user."""
        if user_id in self.chat_sessions:
            del self.chat_sessions[user_id]
            Logger.info(f"Chat session cleared for user: {user_id}")

# Create a singleton instance
Logger.info(f"__name__ = {__name__}") # src.core.gemini_service
if __name__ == "src.core.gemini_service":
    gemini_ai = GeminiService()


# --- Test ---
if __name__ == "__main__":
    # Create a singleton instance
    gemini_ai = GeminiService()
    
    async def print_response(response: AsyncGenerator[str, None]):
        got = False
        prev_chunck = ""
        async for chunk in response:
            if not got:
                Logger.info("Got response:")
                got = True
            #print("Chunk: ")
            print(chunk.replace(prev_chunck, ""), end="")
            prev_chunck = chunk
        print()
    
    async def main():
        Logger.info("---Start Test---")
        
        with open("available_models.txt", "w") as f:
            print("All available models:", file=f)
            for m in genai.list_models():
                if 'generateContent' in m.supported_generation_methods:
                    print(m.name, file=f)
                #print(m.__class__.__name__) # Model
        
        Logger.info("--Start Init--")
        
        test_user_name = "Test User"
        
        #response = await gemini_ai.get_response("test_user", "Hi there!")
        response = gemini_ai.get_streaming_response(test_user_name, "Hi there!")
        #Logger.info("Got response:")
        await print_response(response)
        Logger.info("--End Init--")
        try:
            while True:
                message = input(">> ")
                if message == "exit":
                    break
                Logger.info("Got input message, waiting for response...")
                #response = await gemini_ai.get_response("test_user", message)
                response = gemini_ai.get_streaming_response(test_user_name, message)
                #Logger.info("Got response:")
                await print_response(response)
            Logger.info("---Test End---")
        except (KeyboardInterrupt, EOFError):
            Logger.info("---Test Interrupted---")
    
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("<<<<<Bye!>>>>>>")
    except Exception as err:
        print(type(err))
        print(str(err))