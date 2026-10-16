from __future__ import annotations

import google.generativeai as genai
from google.generativeai import ChatSession, GenerativeModel

import discord
from discord.ext import commands
from discord import app_commands
from discord import User, Member

import json
import asyncio
import functools
from typing import AsyncGenerator, Generator, Optional, Callable, Coroutine

from src.data.api import *
from src.utils import Logger
from src.core.services import history_manager, family_manager

# Chat History
from src.utils import ChatHistoryData
from .gemini_helper import format_chat_history_readable, parse_quota_error, convert_to_sdk_history

# Bot
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from src.core.bot_engine import BotEngine

# Bot Info
from src.data.info import BotInfo

# Tools
from src.core.gemini_toolbox import GeminiToolbox, ToolType

# Count Lock
from src.utils import CountLock, QueueFullError

class GeminiService:
    """
    A service class to handle interactions with Google Gemini AI API.
    Supports dynamic model switching mid-conversation while preserving user chat history.
    """
    # Models
    models: dict[str, GenerativeModel] # {model_name: model_instance}
    no_tool_models: dict[str, GenerativeModel]
    model_names: list[str]
    model_name: str
    model_index: int
    api_key: str | None

    # Instruction
    generation_config: dict[str, int | float]
    instruction: str
    
    # Chat session
    chat_sessions: dict[str, ChatSession] # {user_name: chat_session_object}
    user_model_names: dict[str, str] # {user_name: model_name}
    user_prev_model_names: dict[str, str]

    # User display names
    user_display_names: dict[str, str] # {user_name: user_display_name}
    
    # Gemini tools
    tools: list[ToolType]

    # Count Lock & timeout
    count_lock: CountLock
    timeout: float
    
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

        # Count Lock & timeout
        self.count_lock = CountLock(max_count=2, max_que=2)
        self.timeout = 120.0
        
        # Bot: to report issue to owner
        self.bot = None

        # Candidate models available for switching
        self.model_names = BotInfo.gemini_model_names
        
        # User display names
        self.user_display_names = {}
        
        # Tools & Instructions
        self.tools = GeminiToolbox.tools

        self.instruction = (
            "You are a helpful discord assistent and also a family assistent."
            "You won't make reponses that are too long."
            "When detected Mandirin, please use Traditional Chinese to respond"
        )
        
        # Setting up generation config for better stability
        self.generation_config = {
            "temperature": 0.9,
            "top_p": 1,
            "top_k": 1,
            "max_output_tokens": 2048,
        }
        
        # Dictionaries to store chat sessions and user model names
        self.chat_sessions = {}
        self.user_model_names = {}
        self.user_prev_model_names = {}

        self.models = {}
        self.no_tool_models = {}
        try:
            genai.configure(api_key=self.api_key)
            
            self.model_index = 0
            self.model_name = self.model_names[self.model_index]
            
            for model_name in self.model_names:
                self.models[model_name] = self._create_model_instance(model_name)
        except Exception as e:
            Logger.error(f"Failed to initialize Gemini SDK: {e}")

    # --- Instantiate models ---
    def _create_model_instance(self, model_name: str, has_tools: bool = True) -> GenerativeModel | None:
        """Helper method to construct a GenerativeModel with shared configurations."""
        tools = self.tools if has_tools else None 
        try:
            model_inst = genai.GenerativeModel(
                model_name=model_name,
                generation_config=self.generation_config,
                system_instruction=self.instruction,
                tools=tools
            )
            Logger.info(f"Gemini model [{model_name}] instance{" with no tools" if not has_tools else ""} created successfully.")
            return model_inst
        except Exception as err:
            Logger.warning(f"Failed to create Gemini model [{model_name}].")
            Logger.warning(f"{err.__class__.__name__}: {err}")
            return None

    def get_model_instance(self, model_name: str) -> GenerativeModel | None:
        """Get a model by name or create it if not cached"""
        if model_name not in self.model_names:
            self.models[model_name] = self._create_model_instance(model_name)
            self.model_names.append(model_name)
        return self.models[model_name]

    # --- Tools ---
    async def process_func_tool(self, name: str, args: dict[str, object]):
        return await GeminiToolbox.process_func_tool(name, args)
    
    # --- Pass bot and report to owner ---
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
            await self.bot.report_to_owner(issue_text)

    def get_user_model_name(self, user_name: str) -> str:
        model_name = self.user_model_names.get(user_name, "Nothing")
        return model_name
    
    # --- Save chat history ---
    def pass_user_chat_histories(self, user_name: str):
        """Export the chat histories of a specific user"""
        user_histories = self.export_chat_history(user_name)
        history_manager.pass_history(user_name, user_histories)
    
    def pass_all_chat_histories(self):
        """Export and pass chat histories to history manager"""
        user_names = self.chat_sessions.keys()
        for user_name in user_names:
            user_histories = self.export_chat_history(user_name)
            history_manager.pass_history(user_name, user_histories)
    
    async def save_chat_histories_to_spread(self) -> bool:
        """Save the chat histories to spread via history manager"""
        self.pass_all_chat_histories()
        return await history_manager.save_histories_to_spread()
    
    # --- Export chat history ---
    def get_chat_history(self, user: User | Member | str):
        """Get a chat history object for a user"""
        # Get the user id or name
        if isinstance(user, User) or isinstance(user, Member):
            user_id = str(user.id)
            user_name = user.name
            user_display_name = user.display_name
        else:
            user_id = str(user)
            user_name = str(user)
            user_display_name = user_name
        
        if user_name not in self.chat_sessions:
            chat_history = []
            return chat_history
        
        chat_session = self.chat_sessions[user_name]
        raw_history = chat_session.history
        return raw_history
    
    def export_chat_history(self, user: User | Member | str) -> list[ChatHistoryData]:
        """
        Returns the formatted chat history of a user

        Args:
            user (User, Member, str): The user object or the name of the user

        Returns:
            dict[str, str]: The chat history data
        """
        raw_history = self.get_chat_history(user)
        
        # -- Format the chat history --
        formatted_history = []
        for content in raw_history:
            role = getattr(content, "role", "unknown")
            parts_formatted = []
            
            for part in content.parts:
                part_data = {}
                
                # 1. Text Content
                if hasattr(part, "text") and part.text:
                    part_data = {"type": "text", "text": part.text}
                
                # 2. Tool / Function Call
                elif hasattr(part, "function_call") and part.function_call and part.function_call.name:
                    fc = part.function_call
                    fc.id
                    try:
                        args = dict(fc.args) if fc.args else {}
                    except Exception:
                        args = str(fc.args)
                    part_data = {
                        "type": "function_call",
                        "name": fc.name,
                        "args": args,
                        "id": fc.id
                    }
                
                # 3. Tool / Function Response
                elif hasattr(part, "function_response") and part.function_response and part.function_response.name:
                    fr = part.function_response
                    try:
                        resp = dict(fr.response) if fr.response else {}
                    except Exception:
                        resp = str(fr.response)
                    part_data = {
                        "type": "function_response",
                        "name": fr.name,
                        "response": resp
                    }
                
                # 4. Multimodal / Image Data
                elif hasattr(part, "inline_data") and part.inline_data and part.inline_data.mime_type:
                    part_data = {
                        "type": "inline_data",
                        "mime_type": part.inline_data.mime_type,
                        "data": "<binary_data_omitted>"
                    }
                else:
                    part_data = {"type": "other", "content": str(part)}
                
                parts_formatted.append(part_data)
            
            formatted_history.append({
                "role": role,
                "parts": parts_formatted
            })
        
        return formatted_history
    
    def format_chat_history_readable(self, user: User | Member | str, max_lenth: int | None = None) -> str:
        """
        Formats chat history as a clean, human-readable Markdown transcript.
        
        Args:
            user (User, Member, str): The user object or name
            max_lenth (int, None): The max lenth
        
        Returns:
            out (str):
                The markdown text
        """
        history = self.export_chat_history(user)
        if not history:
            return "No chat history found."
        
        return format_chat_history_readable(history, user, max_lenth)
    
    # --- Chat Session ---
    def get_chat_session(self, user: User | Member | str) -> ChatSession:
        """
        Retrieves or creates a ChatSession for a user.
        If a new target_model is requested and differs from the current active model,
        it seamless switches models while preserving conversation history.
        
        Args:
            user (User, Member, str):
                The user object or the name of the user
        
        Returns:
            chat_session (ChatSession):
                The specific chat session

        """
        # Get the user id or name
        if isinstance(user, User) or isinstance(user, Member):
            # Initialize or retrieve the chat session for this specific user
            id = user.id
            user_id = str(user.id)
            user_name = str(user.name)
            user_display_name = str(user.display_name)
        else:
            id = user
            user_id = str(user)
            user_name = str(user)
            user_display_name = user_name

        # Get family member role
        member_role = ""
        member_dat = family_manager.get_member_data_by_id(id)
        if member_dat:
            member_role = member_dat["role"]
            
        # Cache user display name
        self.user_display_names[user_name] = user_display_name
        
        # Get the model name to use
        model_name_to_use = self.user_model_names.get(user_name, self.model_name)

        # Case 1: Session does not exist yet -> create brand new chat
        if user_name not in self.chat_sessions:
            member_text = f" AKA {member_role}" if member_role else ""
            Logger.info(f"Created new session for user {user_name}{member_text} using model [{model_name_to_use}]")
            model_inst = self.get_model_instance(model_name_to_use)
            self.user_model_names[user_name] = model_name_to_use
            self.user_prev_model_names[user_name] = model_name_to_use
            
            # Gemini remember user name, and also family member role
            member_intro = f" I also have the family member role '{member_role}'" if member_role else ""
            member_response = f", member {member_role} of the family" if member_role else ""
            init_intro: list = [
                {"role": "user", "parts": [f"Hello, you can call me '{user_display_name}'.{member_intro}"]},
                {"role": "model", "parts": [f"Greetings, {user_display_name}! How can I assist you today{member_response}?"]}
            ]
            
            # Get previous saved history
            prev_exported_history = history_manager.session_histories.get(user_name, [])
            if prev_exported_history:
                prev_history = convert_to_sdk_history(prev_exported_history)
                Logger.info(f"Previous history for user {user_name} found, load it into chat session")
            else:
                prev_history = []
                Logger.info(f"The previous history for user {user_name} is clean!")
            
            # You can add a system instruction here if needed via 'history' or model init
            if prev_history:
                current_history = prev_history
            else:
                current_history = init_intro
            self.chat_sessions[user_name] = model_inst.start_chat(
                history=current_history
            )

        # Case 2: Session exists, but model switch requested
        prev_model_name = self.user_prev_model_names.get(user_name, self.model_name)
        if model_name_to_use != prev_model_name:
            Logger.info(f"Switching user {user_name} model from [{prev_model_name}] to [{model_name_to_use}]")

            # Extract existing history from old session
            old_history = self.chat_sessions[user_name].history
            
            # Instantiate new model and pass old history
            new_model_inst = self.get_model_instance(model_name_to_use)
            self.chat_sessions[user_name] = new_model_inst.start_chat(history=old_history)
            self.user_model_names[user_name] = model_name_to_use
            self.user_prev_model_names[user_name] = model_name_to_use
        
        return self.chat_sessions[user_name]

    # --- Switch model ---
    async def rate_limit_switch_global_model(self, quota_id: str, retry_seconds: int | None):
        if not quota_id.startswith("GenerateRequestsPerDayPerProjectPerModel"):
            return
        
        prev_model_name = self.model_name
        self.model_index = self.model_names.index(self.model_name)
        model_cnt = len(self.model_names)
        if self.model_index < model_cnt-1:
            self.model_index += 1
        else:
            self.model_index = 0
        new_model_name = self.model_names[self.model_index]
        self.set_global_model(new_model_name)
        log_msg = f"🪫 Model [{prev_model_name}] got rate limited, switching model to [{new_model_name}]\n"
        log_msg += f"\nQuota id: {quota_id}\n"
        log_msg += f"Retry secondes: {retry_seconds}\n"
        model_name = self.models[prev_model_name].model_name
        log_msg += f"Limited model name: {model_name}"
        Logger.info(log_msg)
        await self.report_to_owner(log_msg)

    def switch_user_model(self, user_name: str, new_model_name: str) -> bool:
        """
        Explicitly switch a specific user's active model without wiping their history.
        """
        if new_model_name not in self.model_names:
            Logger.warning(f"Invalid model name requested: {new_model_name}")
            return False

        #self.get_chat_session(user_name, target_model=new_model_name)
        self.user_model_names[user_name] = new_model_name
        return True

    def set_global_model(self, new_model_name: str) -> bool:
        """
        Changes the model for ALL user sessions.
        """
        if new_model_name not in self.model_names:
            return False

        self.model_name = new_model_name
        self.model_index = self.model_names.index(self.model_name)
        Logger.info(f"Global model changed to [{new_model_name}]")
        for user_name in self.user_model_names:
            self.user_model_names[user_name] = self.model_name
        return True

    def set_global_default_model(self, new_model_name: str) -> bool:
        """
        Changes the default model for all FUTURE sessions.
        """
        if new_model_name not in self.model_names:
            return False
        
        self.model_name = new_model_name
        self.model_index = self.model_names.index(self.model_name)
        Logger.info(f"Global default model changed to [{new_model_name}]")
        return True
    
    # --- Call API Response ---
    async def get_response(self, user: User | Member, prompt: str) -> str:
        """
        Retrieves a response from Gemini, maintaining a unique chat session per user.
        """
        if not self.models:
            return "❌ AI Service is not initialized. Please check API Key."
        
        # Check if the user's display name have changed
        if isinstance(user, User) or isinstance(user, Member):
            user_name = user.name
            user_display_name = user.display_name
        else:
            user_name = str(user)
            user_display_name = user_name
        prev_display_name = self.user_display_names.get(user_name, "")
        display_name_changed = (prev_display_name != "") and (user_display_name != prev_display_name)
        if display_name_changed:
            display_name_text = f"Just a reminder that I have changed my name from '{prev_display_name}' to '{user_display_name}'!\n"
        else:
            display_name_text = ""
        
        Logger.info(f"AI Request | User: {user_name} | Prompt: {prompt[:30]}...")
        
        try:
            # Initialize or retrieve the chat session for this specific user
            chat = self.get_chat_session(user)
            chat.enable_automatic_function_calling = True
            Logger.info("Got chat session, waiting for response...")
            
            # Use the default event loop to run the blocking SDK call in a separate thread
            loop = asyncio.get_event_loop()
            
            # Using functools.partial to ensure arguments are passed correctly to the executor
            send_func = functools.partial(chat.send_message, display_name_text+prompt)
            
            # Executing the synchronous SDK call without blocking the Discord heart-beat
            try:
                # Limit the entire request (including SDK automatic retries) to a maximum execution time of 120 seconds.
                response = await asyncio.wait_for(
                    chat.send_message_async(display_name_text+prompt),
                    timeout=BotInfo.gemini_response_timeout
                )
            except asyncio.TimeoutError:
                Logger.warning(f"Gemini API timeout for user {user.name} (Possible 503 or server queue)")
                return "⚠️ The Google AI server is currently busy (request timed out); please try again later."

            # Pass user history to history manager
            self.pass_user_chat_histories(user_name)
            
            fn_call = response.candidates[0].content.parts[0].function_call
            if fn_call:
                Logger.info(f"Gemini required function: {fn_call.name}")
                Logger.info(f"Gemini passed arguments: {fn_call.args}")
            
            if response and response.text:
                Logger.info(f"The AI has completed its response for {user.name}")
                response_text = response.text
                return response.text
            else:
                return "❌ AI returned an empty response."
            
        except Exception as err:
            # Handle specific error cases (like safety filters or API limits)
            rate_limited = False
            error_msg = str(err)
            if "429" in error_msg:
                error_msg = "\n" + error_msg

            Logger.warning(f"Gemini API Error: {err.__class__.__name__}")
            Logger.warning(f"Gemini API Error: {error_msg}")
            
            # Handle 429
            if "429" in error_msg:
                quota_info = parse_quota_error(error_msg)
                quota_id = quota_info["quota_id"]
                retry_seconds = quota_info["retry_seconds"]
                user_model_name = self.get_user_model_name(user_name)
                log_text = f"🪫 Rate limit hit (429) for model `{user_model_name}`. Please try later.\n"
                log_text += f"* quota_id: `{quota_id}`\n"
                log_text += f"* retry_seconds: `{retry_seconds}`\n"
                model_name = self.models[user_model_name].model_name
                log_text += f"* model_name: `{model_name}`"
                Logger.warning(log_text)
                await self.rate_limit_switch_global_model(quota_id, retry_seconds)
                return log_text

            issue_text = f"⚠️ User {user.display_name}({user.name}) encountered Gemini API error. Final Error:\n{err}"
            Logger.warning(issue_text)
            await self.report_to_owner(issue_text)
            
            # Check for common status codes in the error string
            if "404" in error_msg:
                issue_text = f"❌ Model not found (404). Please verify the model name '{self.model_name}'."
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
        if not self.models:
            yield "❌ AI Service is offline."
            return

        # Check if the user's display name have changed
        if isinstance(user, User) or isinstance(user, Member):
            user_name = user.name
            user_display_name = user.display_name
        else:
            user_name = str(user)
            user_display_name = user_name
        prev_display_name = self.user_display_names.get(user_name, "")
        display_name_changed = (prev_display_name != "") and (user_display_name != prev_display_name)
        if display_name_changed:
            display_name_text = f"Just a reminder that I have changed my name from '{prev_display_name}' to '{user_display_name}'!\n"
        else:
            display_name_text = ""
        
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
        
        
        try:
            # Note: It is generally not recommended to use chat_session.history for conversations containing images,
            # because images in the history will quickly consume tokens. Use generate_content directly.
            if has_image:
                Logger.info("Image detected, generate content directly")
                def generate_func():
                    # Use generate_content to support multimodal input
                    return self.models[self.model_name].generate_content(content, stream=True)
            else:
                Logger.info("No image detected, use chat session")
                # Initialize or retrieve the chat session for this specific user
                chat = self.get_chat_session(user)
                chat.enable_automatic_function_calling = False
                generate_func = functools.partial(chat.send_message, display_name_text+prompt, stream=True)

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
            
            # Pass user history to history manager
            self.pass_user_chat_histories(user_name)
                    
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
                log_msg = f"❌ Model not found (404). Please verify the model name '{self.model_name}'."
                Logger.warning(log_msg)
                yield log_msg
            elif "429" in error_msg:
                log_msg = f"🪫 Rate limit hit (429). Please wait and retry..."
                Logger.warning(log_msg)
                await self.rate_limit_switch_global_model()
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
    
    def clear_session(self, user_name: str):
        """Reset (delete) the conversation history for a specific user."""
        if user_name in self.chat_sessions:
            del self.chat_sessions[user_name]
            Logger.info(f"Chat session cleared for user: {user_name}")

# Create a singleton instance
Logger.info(f"__name__ = {__name__}") # src.core.gemini_service
if __name__ == "src.core.gemini_service":
    GeminiAI = GeminiService()


# --- Test ---
if __name__ == "__main__":
    # Create a singleton instance
    GeminiAI = GeminiService()
    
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
        
        #Logger.info("--Start Init--")
        
        test_user_name = "Test User"
        
        #response = await GeminiAI.get_response("test_user", "Hi there!")
        #response = GeminiAI.get_streaming_response(test_user_name, "Hi there!")
        #Logger.info("Got response:")
        #await print_response(response)
        #Logger.info("--End Init--")
        try:
            while True:
                message = input(">> ")
                if message == "exit":
                    break
                Logger.info("Got input message, waiting for response...")
                #response = await GeminiAI.get_response("test_user", message)
                response = GeminiAI.get_streaming_response(test_user_name, message)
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