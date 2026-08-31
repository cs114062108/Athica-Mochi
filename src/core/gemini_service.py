from __future__ import annotations

import google.generativeai as genai
from google.generativeai import ChatSession, GenerativeModel

import discord
from discord.ext import commands
from discord import app_commands
from discord import User, Member

import asyncio
import functools
from typing import AsyncGenerator, Generator, Optional, Callable, Coroutine

from src.data.api import *
from src.utils import Logger
from src.core.services import spread_manager

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from src.core.bot_engine import BotEngine

# Tools
from src.core.gemini_tools import GeminiToolbox

class GeminiService:
    """
    A service class to handle interactions with Google Gemini AI API.
    Supports chat history per user and exponential backoff for error handling.
    """
    # Model
    model: GenerativeModel
    model_names: list[str]
    model_name: str
    # Chat session
    chat_sessions: dict[str, ChatSession]
    api_key: str | None
    # Gemini tools
    tools: list[Callable | Coroutine]
    # Bot: to report issue to owner
    bot: BotEngine | None
    
    def __init__(self):
        # Initialize the API configuration
        if IS_CLOUD:
            self.api_key = GEMINI_API_KEY
        else:
            Logger.info("Not on cloud, use local key")
            self.api_key = GEMINI_API_LOCAL_KEY
            #self.api_key = GEMINI_API_LOCAL_KEY_2
        
        if not self.api_key:
            Logger.warning("Gemini API Key is missing. AI features will be disabled.")
            return

        # Bot: to report issue to owner
        self.bot = None

        # Model
        self.model_names = [
            "gemini-3.7-flash",
            "gemini-3.6-flash",
            "gemini-3.5-flash"
        ]
        
        # Tools
        self.tools = GeminiToolbox.tools
        self.get_tools()

        instruction: str = f"""
        You are a helpful discord assistent and also a family assistent. You won't make reponses that are too long. 
        When detected Mandirin, please use Traditional Chinese to respond
        """ 
        
        try:
            genai.configure(api_key=self.api_key)
            
            # Use 'gemini-2.5-flash-preview-09-2025' for fast and cost-effective responses
            #model_tp = 'gemini-2.5-flash-preview-09-2025'
            if IS_CLOUD:
                self.model_name = self.model_names[0]
            else:
                self.model_name = self.model_names[1]
            
            # Setting up generation config for better stability
            generation_config = {
                "temperature": 0.9,
                "top_p": 1,
                "top_k": 1,
                "max_output_tokens": 2048,
            }
            
            self.model = genai.GenerativeModel(
                model_name=self.model_name,
                generation_config=generation_config,
                system_instruction=instruction,
                tools=self.tools
            )
            
            Logger.info(f"Gemini model [{self.model_name}] instance created successfully.")
            
            # Dictionary to store chat sessions: {user_id: chat_session_object}
            self.chat_sessions = {}
        except Exception as e:
            Logger.error(f"Failed to initialize Gemini SDK: {e}")
            self.model = None

    def get_tools(self):
        self.tools = GeminiToolbox.tools

    def pass_bot(self, bot: BotEngine):
        """Pass the bot to gemini service"""
        self.bot = bot
        if self.bot is not None:
            Logger.info(f"Bot {self.bot.__class__.__name__} passed to gemini_service")
            GeminiToolbox.pass_bot(bot)
        else:
            Logger.warning("Error passing bot to gemini service")
    
    async def report_to_owner(self, issue_text: str):
        if self.bot:
            await self.bot.send_to_owner(issue_text)

    async def process_func_tool(self, name: str, args: dict[str, object]):
        return await GeminiToolbox.process_func_tool(name, args)
    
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
                Logger.info(f"The AI has completed its response for {user.name}")
                return response.text
            else:
                return "❌ AI returned an empty response."
            
        except Exception as e:
            # Handle specific error cases (like safety filters or API limits)
            rate_limited = False
            error_msg = str(e)
            if "429" in error_msg:
                error_msg = "\n" + error_msg

            Logger.warning(f"Gemini API Error: {e.__class__.__name__}")
            Logger.warning(f"Gemini API Error: {error_msg}")
            
            # Handle 429
            if "429" in error_msg:
                log_text = f"🪫 Rate limit hit (429) for model '{self.model_name}'. Please try later"
                Logger.warning(log_text)
                return log_text

            issue_text = f"User {user.name} Gemini API error with user {user.name}. Final Error:\n{e}"
            Logger.warning(issue_text)
            await self.report_to_owner(issue_text)
            
            # Check for common status codes in the error string
            if "404" in error_msg:
                issue_text = f"❌ Model not found (404). Please verify the model name '{self.model.model_name}'."
                Logger.warning(issue_text)
                await self.report_to_owner(issue_text)
            if "403" in error_msg:
                issue_text = "❌ Permission denied (403). Your API Key might not have access to this model."
                Logger.warning(issue_text)
                await self.report_to_owner(issue_text)
            
            return "⚠️ Some error occured when calling the AI. Please report to the owner, MEOW~"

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
                name = fn_call.name
                args = fn_call.args
                args_dict = dict(args)
                if fn_call:
                    Logger.info(f"Gemini required function: {name}")
                    Logger.info(f"Gemini passed arguments: {args}")
                    Logger.info(f"Gemini passed arguments: {args_dict}")
                    await self.process_func_tool(name, args_dict)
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
            Logger.warning(f"Streaming Error for user {user.name}: {"\n" if "429" in error_msg else ""}{error_msg}")
            
            # Check for common status codes in the error string
            if "404" in error_msg:
                log_msg = f"❌ Model not found (404). Please verify the model name '{self.model.model_name}'."
                Logger.warning(log_msg)
                yield log_msg
            elif "429" in error_msg:
                log_msg = f"🪫 Rate limit hit (429). Please wait and retry..."
                Logger.warning(log_msg)
                yield log_msg
            elif "403" in error_msg:
                log_msg = "❌ Permission denied (403). Your API Key might not have access to this model."
                Logger.warning(log_msg)
                yield log_msg
            else:
                log_msg = f"❌ User {user.name} encountered an error when getting streaming response from Gemini AI: {str(e)}"
                Logger.warning(log_msg)
                await self.report_to_owner(log_msg)
                yield f"❌ Error when getting streaming response from Gemini AI."
    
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