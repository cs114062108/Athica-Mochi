from __future__ import annotations

import json
import asyncio
from typing import Sequence

import discord
from discord import User, Member
from discord import Interaction

# Bot
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from src.core.bot_engine import BotEngine

# API
from src.data.api import *
# Load
from src.utils import loader
from src.utils.loader import SAVES_DIR
# Logger
from src.utils import Logger

# Chat History Data
from src.utils import typed_dict_get_keys
from src.utils import ChatHistoryData, ChatHistoryPart, ChatFunctionCallResponse
from src.utils import HistoryRow, FnCallRow, FnResRow
from src.core.gemini_helper import format_chat_history_readable

# Bot Info
from src.data.info import BotInfo

# Google Spreadsheat
import gspread
from gspread import Spreadsheet, Worksheet
from src.core.managers import SpreadManager

class HistoryManager():
    # Spreads
    spread_manager: SpreadManager
    gemini_spreadsheet_name: str | None
    
    # -- History --
    # History data
    session_histories: dict[str, list[ChatHistoryData]]
    texts: list[str | ChatHistoryPart]
    fn_calls: list[ChatHistoryPart]
    fn_responses: list[ChatHistoryPart]
    
    # Mappings
    session_names: list[str]
    types: list[str]
    arg_types: list[type]
    fn_names: list[str]
    strings: list[str]
    
    # Worksheet name
    
    # Spread row indexs
    histroy_row_index: str = 0
    session_row_index: str = 0
    fn_name_row_index: str = 0
    string_row_index: str = 0
    text_row_index: str = 0
    fn_call_row_index: str = 0
    fn_res_row_index: str = 0
    
    # History spread rows
    updated: bool
    rows_created: bool
    history_rows: list[HistoryRow]
    session_name_rows: list[dict[str, str]]
    fn_name_rows: list[dict[str, str]]
    string_rows: list[dict[str, str]]
    text_rows: list[dict[str, str]]
    fn_call_rows: list[FnCallRow]
    fn_response_rows: list[FnResRow]
    
    def __init__(self, spread_manager: SpreadManager):
        self.spread_manager = spread_manager
        # Please ensure that the correct spreadsheet name is entered in the environmental variables or here.
        
        # Seperate test gemini test history from formal to different spreads
        if IS_CLOUD:
            self.gemini_spreadsheet_name = GEMINI_SPREADSHEET_NAME
        else:
            self.gemini_spreadsheet_name = TEST_GEMINI_SPREADSHEET_NAME
        
        # -- History --
        # History data
        self.session_histories = {}
        self.texts = []
        self.fn_calls = []
        self.fn_responses = []
        
        # Mappings
        self.session_names = []
        self.types = [
            "text",
            "function_call",
            "function_response"
        ]
        self.arg_types = [
            str,
            float,
            int
        ]
        self.fn_names = []
        self.strings = []
        
        # History spread rows
        self.updated = False
        self.rows_created = False
        self.history_rows = []
        self.session_name_rows = []
        self.fn_name_rows = []
        self.string_rows = []
        self.text_rows = []
        self.fn_call_rows = []
        self.fn_response_rows = []
    
    # --- History API functions ---
    def pass_history(self, session_name: str, histories: list[ChatHistoryData]):
        """Pass history data of a chat session to the manager"""
        prev_histories = self.session_histories.get(session_name)
        if prev_histories:
            if prev_histories == histories:
                return
        
        self.session_histories[session_name] = histories
        self.updated = True
        self.rows_created = False
    
    # --- Setup ---
    async def setup(self):
        await self.load_histories_from_spread()
    
    # --- Pass bot and report to owner ---
    def pass_bot(self, bot: BotEngine):
        """Pass the bot to monster_manager"""
        self.bot = bot
        if self.bot is not None:
            Logger.info(f"Bot {self.bot.__class__.__name__} passed to monster_manager")
        else:
            Logger.warning("Error passing bot")

    async def report_to_owner(self, issue_text: str):
        if self.bot:
            await self.bot.report_to_owner(issue_text)
    
    # --- Export chat history ---
    def get_chat_histories(self, user: User | Member | str) -> list[ChatHistoryData]:
        """Get the stored chat history of a user"""
        
        # Get the user id or name
        if isinstance(user, User) or isinstance(user, Member):
            user_id = str(user.id)
            user_name = user.name
        else:
            user_id = str(user)
            user_name = str(user)
            
        histories = self.session_histories.get(user_name, [])
        
        return histories
    
    def get_chat_history_readable(self, user: User | Member | str, max_lenth: int | None = None) -> str:
        """Get the stored chat history of a user in readable markdown format"""
        histories = self.get_chat_histories(user)
        formatted = format_chat_history_readable(histories, user, max_lenth)
        return formatted
    
    # --- Load from rows ---
    async def load_histories_from_spread(self):
        tasks = [
            self.history_worksheet_get_records(),
            self.session_name_worksheet_get_records(),
            self.fn_name_worksheet_get_records(),
            self.strings_worksheet_get_records(),
            self.text_worksheet_get_records(),
            self.fn_call_worksheet_get_records(),
            self.fn_res_worksheet_get_records()
        ]
        
        (
            self.history_rows,
            self.session_name_rows,
            self.fn_name_rows,
            self.string_rows,
            self.text_rows,
            self.fn_call_rows,
            self.fn_response_rows
        ) = await asyncio.gather(*tasks)
        
        self.from_rows()
    
    def from_rows(self):
        self.mapping_from_rows()
        self.parts_from_rows()
        self.histories_from_rows()
    
    def mapping_from_rows(self):
        self.session_names = []
        self.fn_names = []
        self.strings = []
        
        for session_name_row in self.session_name_rows:
            self.session_names.append(str(session_name_row["name"]))
        
        for fn_name_row in self.fn_name_rows:
            self.fn_names.append(str(fn_name_row["name"]))
        
        for string_row in self.string_rows:
            self.strings.append(str(string_row["value"]))
    
    def parts_from_rows(self):
        self.texts = []
        self.fn_calls = []
        self.fn_responses = []
        
        for text_row in self.text_rows:
            text_part: ChatHistoryPart = {}
            text_part["type"] = "text"
            text_part["text"] = str(text_row["text"])
            self.texts.append(text_part)
        
        for fn_call_row in self.fn_call_rows:
            fn_call_part: ChatHistoryPart = {}
            
            index = fn_call_row["index"]
            #fn_call_part["index"] = index
                        
            fn_call_part["type"] = "function_call"
            fn_call_part["name"] = self.fn_names[fn_call_row["fn_name"]]
            fn_call_part["args"] = {}
            fn_call_part["id"] = fn_call_row["id"]
            
            if len(self.fn_calls) < index+1:
                self.fn_calls.append(fn_call_part)
            
            if fn_call_row["arg_type"] != -1:
                name = fn_call_row["arg_name"]
                name = self.strings[name]
                
                value = fn_call_row["arg_value"]
                if fn_call_row["arg_type"] == 0:
                    value = self.strings[value]
                arg_type = self.arg_types[fn_call_row["arg_type"]]
                value = arg_type(value)
                
                self.fn_calls[index]["args"][name] = value
                
        
        for fn_res_row in self.fn_response_rows:
            fn_res_part: ChatHistoryPart = {}
            fn_res_part["type"] = "function_response"
            fn_res_part["name"] = self.fn_names[fn_res_row["fn_name"]]
            res_type = self.arg_types[fn_res_row["res_type"]]
            fn_res_part["response"] = {"result": res_type(fn_res_row["res_value"])}
            self.fn_responses.append(fn_res_part)
    
    def histories_from_rows(self):
        self.session_histories = {}
        
        for history_row in self.history_rows:
            session_name = self.session_names[history_row["session_id"]]
            if session_name not in self.session_histories:
                self.session_histories[session_name] = []
            session_history: list[ChatHistoryData] = self.session_histories[session_name]
            
            history: ChatHistoryData = {}
            
            his_index = history_row["index"]
            #history["index"] = his_index
            
            history["role"] = history_row["role"]
            history["parts"] = []
            
            if len(session_history) < his_index+1:
                session_history.append(history)
            
            idx_history = session_history[his_index]
            
            # Get part
            part_type = history_row["type"]
            part_id = history_row["part_id"]
            part: ChatHistoryPart = {}
            match (part_type):
                case 0:
                    part = self.texts[part_id]
                case 1:
                    part = self.fn_calls[part_id]
                case 2:
                    part = self.fn_responses[part_id]
            
            idx_history["parts"].append(part)
    
    # --- Export to spread ---
    def split_histories(self):
        self.texts = []
        self.fn_calls = []
        self.fn_responses = []
        his_idx = 0
        for session_name, histories in self.session_histories.items():
            for history in histories:
                for part in history["parts"]:
                    match (part["type"]):
                        case "text":
                            self.texts.append(part["text"])
                        case "function_call":
                            if not ("id" in part):
                                part["id"] = f"call_{6767+his_idx}"
                            self.fn_calls.append(part)
                        case "function_response":
                            self.fn_responses.append(part)
                his_idx += 1
    
    def creat_mappings(self):
        self.session_names = []
        self.fn_names = []
        self.strings = []
        
        for session_name, histories in self.session_histories.items():
            self.session_names.append(session_name)
            for history in histories:
                for part in history["parts"]:
                    match (part["type"]):
                        case "text":
                            pass
                        case "function_call":
                            fn_name = part["name"]
                            if fn_name not in self.fn_names:
                                self.fn_names.append(fn_name)
                            fn_args = part["args"]
                            for arg_name, arg_val in fn_args.items():
                                if arg_name not in self.strings:
                                    self.strings.append(arg_name)
                                if isinstance(arg_val, str):
                                    if arg_val not in self.strings:
                                        self.strings.append(arg_val)
                        case "function_response":
                            fn_name = part["name"]
                            if fn_name not in self.fn_names:
                                self.fn_names.append(fn_name)
    
    def create_mapping_rows(self):
        self.session_name_rows = []
        self.fn_name_rows = []
        self.string_rows = []
        
        for index, session_name in enumerate(self.session_names):
            self.session_name_rows.append({"index": index, "name": session_name})
        
        for index, fn_name in enumerate(self.fn_names):
            self.fn_name_rows.append({"index": index, "name": fn_name})
        
        for index, string in enumerate(self.strings):
            self.string_rows.append({"index": index, "value": string})
    
    def creat_history_rows(self):
        self.history_rows = []
        self.text_rows = []
        self.fn_call_rows = []
        self.fn_response_rows = []
        
        for index, text in enumerate(self.texts):
            self.text_rows.append({"index": index, "text": text})
        
        # -- function calls --
        for index, fn_call in enumerate(self.fn_calls):
            fn_call_index = index
            fn_call_name = self.fn_names.index(fn_call["name"])
            fn_call_id = fn_call.get("id", f"call_{6767+index}")
            fn_call_row: FnCallRow = {"index": fn_call_index, "fn_name": fn_call_name}
            args = fn_call["args"]
            if args:
                for arg_name, arg_value in args.items():
                    fn_call_row: FnCallRow = {"index": fn_call_index, "fn_name": fn_call_name}
                    fn_call_row["arg_type"] = self.arg_types.index(type(arg_value))
                    fn_call_row["arg_name"] = self.strings.index(arg_name)
                    fn_call_row["arg_value"] = self.strings.index(arg_value) if isinstance(arg_value, str) else arg_value
                    fn_call_row["id"] = fn_call_id
                    self.fn_call_rows.append(fn_call_row)
            else:
                fn_call_row["arg_type"] = -1
                fn_call_row["arg_name"] = ""
                fn_call_row["arg_value"] = ""
                fn_call_row["id"] = fn_call_id
                self.fn_call_rows.append(fn_call_row)
        
        # -- function response --
        for index, fn_res in enumerate(self.fn_responses):
            fn_res_row: FnResRow = {}
            fn_res_row["index"] = index
            fn_res_row["fn_name"] = self.fn_names.index(fn_res["name"])
            fn_res_row["res_type"] = self.arg_types.index(type(fn_res["response"]["result"]))
            fn_res_row["res_value"] = fn_res["response"]["result"]
            self.fn_response_rows.append(fn_res_row)
        
        # -- histories --
        session_id = 0
        text_id = 0
        fn_call_id = 0
        fn_res_id = 0
        
        for session_name, histories in self.session_histories.items():
            index = 0 # index of history of each session
            for history in histories:
                part_seq = 0 # index of part of each history
                for part in history["parts"]:
                    history_row: HistoryRow = {}
                    history_row["session_id"] = session_id
                    history_row["index"] = index
                    history_row["role"] = history["role"]
                    history_row["part_seq"] = part_seq
                    match (part["type"]):
                        case "text":
                            history_row["type"] = 0
                            history_row["part_id"] = text_id
                            text_id += 1
                        case "function_call":
                            history_row["type"] = 1
                            history_row["part_id"] = fn_call_id
                            fn_call_id += 1
                        case "function_response":
                            history_row["type"] = 2
                            history_row["part_id"] = fn_res_id
                            fn_res_id += 1
                    
                    self.history_rows.append(history_row)
                    part_seq += 1
                    
                index += 1
            
            session_id += 1
    
    def create_rows(self):
        self.split_histories()
        self.creat_mappings()
        self.create_mapping_rows()
        self.creat_history_rows()
        self.rows_created = True
    
    async def save_histories_to_spread(self) -> bool:
        if not self.updated:
            return False
        
        if not self.rows_created:
            self.create_rows()

        Logger.info("Chat history updated, saving to spreads")
        
        history_srows = []
        for row in self.history_rows:
            srow = [str(val) for key, val in row.items()]
            history_srows.append(srow)
        
        session_name_srows = []
        for row in self.session_name_rows:
            srow = [str(val) for key, val in row.items()]
            session_name_srows.append(srow)
        
        fn_name_srows = []
        for row in self.fn_name_rows:
            srow = [str(val) for key, val in row.items()]
            fn_name_srows.append(srow)
        
        string_srows = []
        for row in self.string_rows:
            srow = [str(val) for key, val in row.items()]
            string_srows.append(srow)
        
        text_srows = []
        for row in self.text_rows:
            srow = [str(val) for key, val in row.items()]
            text_srows.append(srow)
        
        fn_call_srows = []
        for row in self.fn_call_rows:
            srow = [str(val) for key, val in row.items()]
            fn_call_srows.append(srow)
        
        fn_res_srows = []
        for row in self.fn_response_rows:
            srow = [str(val) for key, val in row.items()]
            fn_res_srows.append(srow)
        
        tasks = [
            self.history_worksheet_replace_all(history_srows),
            self.session_name_worksheet_replace_all(session_name_srows),
            self.fn_name_worksheet_replace_all(fn_name_srows),
            self.strings_worksheet_replace_all(string_srows),
            self.text_worksheet_replace_all(text_srows),
            self.fn_call_worksheet_replace_all(fn_call_srows),
            self.fn_res_worksheet_replace_all(fn_res_srows)
        ]
        
        await asyncio.gather(*tasks)
        
        # Reset update state
        self.updated = False
        self.rows_created = False
        return True
    
    # --- Spread Helpers ---    
    async def get_or_create_gemini_worksheet(self, worksheet_name: str, headers: list[str]) -> Worksheet:
        """Get or create gemini worksheet"""
        if not self.spread_manager.client:
            return None
        
        return await self.spread_manager.get_or_create_worksheet(self.gemini_spreadsheet_name, worksheet_name, headers)
    
    async def gemini_worksheet_overwrite_all(self, worksheet_name: str, headers: list[str], rows: Sequence[Sequence[str | int | float]]):
        sheet = await self.get_or_create_gemini_worksheet(worksheet_name, headers)
        if not sheet:
            return
        
        await self.spread_manager.sheet_overwrite_all(sheet, headers, rows)
    
    # -- session name --
    async def get_session_name_worksheet(self) -> Worksheet:
        worksheet_name = "session_names"
        headers = ["index", "name"]
        return await self.get_or_create_gemini_worksheet(worksheet_name, headers)
    
    async def session_name_worksheet_replace_all(self, rows: Sequence[Sequence[str | int | float]]):
        worksheet_name = "session_names"
        headers = ["index", "name"]
        return await self.gemini_worksheet_overwrite_all(worksheet_name, headers, rows)
    
    async def session_name_worksheet_get_records(self) -> list[dict[str, int | float | str]]:
        sheet = await self.get_session_name_worksheet()
        return await self.spread_manager.sheet_get_all_records(sheet)
    
    # -- fn name --
    async def get_fn_name_worksheet(self) -> Worksheet:
        worksheet_name = "fn_names"
        headers = ["index", "name"]
        return await self.get_or_create_gemini_worksheet(worksheet_name, headers)
    
    async def fn_name_worksheet_replace_all(self, rows: Sequence[Sequence[str | int | float]]):
        worksheet_name = "fn_names"
        headers = ["index", "name"]
        return await self.gemini_worksheet_overwrite_all(worksheet_name, headers, rows)
    
    async def fn_name_worksheet_get_records(self) -> list[dict[str, int | float | str]]:
        sheet = await self.get_fn_name_worksheet()
        return await self.spread_manager.sheet_get_all_records(sheet)
    
    # -- strings --
    async def get_strings_worksheet(self) -> Worksheet:
        worksheet_name = "strings"
        headers = ["index", "value"]
        return await self.get_or_create_gemini_worksheet(worksheet_name, headers)
    
    async def strings_worksheet_replace_all(self, rows: Sequence[Sequence[str | int | float]]):
        worksheet_name = "strings"
        headers = ["index", "value"]
        return await self.gemini_worksheet_overwrite_all(worksheet_name, headers, rows)
    
    async def strings_worksheet_get_records(self) -> list[dict[str, int | float | str]]:
        sheet = await self.get_strings_worksheet()
        return await self.spread_manager.sheet_get_all_records(sheet)
    
    # -- text --
    async def get_text_worksheet(self) -> Worksheet:
        worksheet_name = "text"
        headers = ["index", "text"]
        return await self.get_or_create_gemini_worksheet(worksheet_name, headers)

    async def text_worksheet_replace_all(self, rows: Sequence[Sequence[str | int | float]]):
        worksheet_name = "text"
        headers = ["index", "text"]
        return await self.gemini_worksheet_overwrite_all(worksheet_name, headers, rows)
    
    async def text_worksheet_get_records(self) -> list[dict[str, int | float | str]]:
        sheet = await self.get_text_worksheet()
        return await self.spread_manager.sheet_get_all_records(sheet)
    
    # -- histories --
    async def get_history_worksheet(self) -> Worksheet:
        worksheet_name = "histories"
        headers = typed_dict_get_keys(HistoryRow)
        return await self.get_or_create_gemini_worksheet(worksheet_name, headers)
    
    async def history_worksheet_replace_all(self, rows: Sequence[Sequence[str | int | float]]):
        worksheet_name = "histories"
        headers = typed_dict_get_keys(HistoryRow)
        return await self.gemini_worksheet_overwrite_all(worksheet_name, headers, rows)
    
    async def history_worksheet_get_records(self) -> list[dict[str, int | float | str]]:
        sheet = await self.get_history_worksheet()
        return await self.spread_manager.sheet_get_all_records(sheet)
    
    # -- fn call --
    async def get_fn_call_worksheet(self) -> Worksheet:
        worksheet_name = "function_call"
        headers = typed_dict_get_keys(FnCallRow)
        return await self.get_or_create_gemini_worksheet(worksheet_name, headers)
    
    async def fn_call_worksheet_replace_all(self, rows: Sequence[Sequence[str | int | float]]):
        worksheet_name = "function_call"
        headers = typed_dict_get_keys(FnCallRow)
        return await self.gemini_worksheet_overwrite_all(worksheet_name, headers, rows)
    
    async def fn_call_worksheet_get_records(self) -> list[dict[str, int | float | str]]:
        sheet = await self.get_fn_call_worksheet()
        return await self.spread_manager.sheet_get_all_records(sheet)
    
    # -- fn res --
    async def get_fn_res_worksheet(self) -> Worksheet:
        worksheet_name = "function_response"
        headers = typed_dict_get_keys(FnResRow)
        return await self.get_or_create_gemini_worksheet(worksheet_name, headers)

    async def fn_res_worksheet_replace_all(self, rows: Sequence[Sequence[str | int | float]]):
        worksheet_name = "function_response"
        headers = typed_dict_get_keys(FnResRow)
        return await self.gemini_worksheet_overwrite_all(worksheet_name, headers, rows)
    
    async def fn_res_worksheet_get_records(self) -> list[dict[str, int | float | str]]:
        sheet = await self.get_fn_res_worksheet()
        return await self.spread_manager.sheet_get_all_records(sheet)
    
    # --- JSONfy test ---
    def history_to_dict(self) -> dict[str, object]:
        dat = {}
        dat["histories"] = self.session_histories
        dat["text"] = self.texts
        dat["function_call"] = self.fn_calls
        dat["function_response"] = self.fn_responses
        return dat
    
    def json_save_history_dict(self):
        try:
            path = SAVES_DIR / "histories.json"
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.history_to_dict(), f, indent=2, ensure_ascii=False)
            Logger.info(f"History dict saved to {path}")
        except Exception as e:
            Logger.warning(f"Failed to history dict: {e}")
    
    def mappings_to_dict(self) -> dict[str, object]:
        dat = {}
        dat["session_names"] = self.session_names
        dat["types"] = self.types
        dat["arg_types"] = [tp.__name__ for tp in self.arg_types]
        dat["fn_names"] = self.fn_names
        dat["strings"] = self.strings
        return dat

    def json_save_mappings_dict(self):
        try:
            path = SAVES_DIR / "mappings.json"
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.mappings_to_dict(), f, indent=2, ensure_ascii=False)
            Logger.info(f"Mappings dict saved to {path}")
        except Exception as e:
            Logger.warning(f"Failed to save mappings dict: {e}")
    
    def load_rows_from_json(self):
        try:
            path = SAVES_DIR / "rows.json"
            with open(path, "r", encoding="utf-8") as f:
                dat: dict[str, object] = json.load(f)
                
            self.history_rows = dat.get("histories", [])
            self.session_name_rows = dat.get("session_names", [])
            self.fn_name_rows = dat.get("fn_names", [])
            self.string_rows = dat.get("strings", [])
            self.text_rows = dat.get("text", [])
            self.fn_call_rows = dat.get("function_call", [])
            self.fn_response_rows = dat.get("function_response", [])
            
            Logger.info(f"Rows dict loaded from {path}")
        except Exception as e:
            Logger.warning(f"Failed to laod rows dict: {e}")
    
    def rows_to_dict(self) -> dict[str, object]:
        dat = {}
        dat["histories"] = self.history_rows
        dat["session_names"] = self.session_name_rows
        dat["fn_names"] = self.fn_name_rows
        dat["strings"] = self.string_rows
        dat["text"] = self.text_rows
        dat["function_call"] = self.fn_call_rows
        dat["function_response"] = self.fn_response_rows
        return dat
    
    def json_save_rows_dict(self):
        try:
            path = SAVES_DIR / "rows.json"
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.rows_to_dict(), f, indent=2, ensure_ascii=False)
            Logger.info(f"Rows dict saved to {path}")
        except Exception as e:
            Logger.warning(f"Failed to save rows dict: {e}")