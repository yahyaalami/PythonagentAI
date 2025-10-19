import json
from typing import Optional
from terminal_colors import TerminalColors as tc

class StreamEventHandler:
    """Handle OpenAI ChatCompletion.stream() events and function calls."""
    def __init__(self):
        # Captured function call info
        self.function_name: Optional[str] = None
        self.function_args: str = ""

    def handle_stream(self, response_iterator):
        """
        Consume an OpenAI ChatCompletion.stream iterator:
        - Print content tokens in blue as they arrive
        - Capture any function_call name and args
        Returns the full assistant message text.
        """
        full_message = ""
        print()  # start on new line
        for chunk in response_iterator:
            delta = chunk.choices[0].delta

            # Print and accumulate content tokens
            text = delta.get("content")
            if text:
                print(f"{tc.BLUE}{text}{tc.RESET}", end="", flush=True)
                full_message += text

            # Capture function_call deltas
            fc = delta.get("function_call")
            if fc:
                if fc.get("name"):
                    self.function_name = fc["name"]
                if fc.get("arguments"):
                    self.function_args += fc["arguments"]
        print()  # newline after stream
        return full_message

    def get_function_call(self):
        """
        If a function was called, return a tuple (name, args_dict).
        Otherwise, returns (None, None).
        """
        if not self.function_name:
            return None, None
        try:
            args = json.loads(self.function_args)
        except json.JSONDecodeError:
            args = {}
        return self.function_name, args
