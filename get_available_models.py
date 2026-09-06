from __future__ import annotations

import google.generativeai as genai

from src.data.api import GEMINI_API_LOCAL_KEY, GEMINI_API_LOCAL_KEY_2

if __name__ == "__main__":
    genai.configure(api_key=GEMINI_API_LOCAL_KEY)

    with open("available_models.txt", "w") as f:
        print("All available models:", file=f)
        for m in genai.list_models():
            if 'generateContent' in m.supported_generation_methods:
                print(m.name, file=f)
            #print(m.__class__.__name__) # Model
    
    #genai.configure(api_key=GEMINI_API_LOCAL_KEY_2)
    