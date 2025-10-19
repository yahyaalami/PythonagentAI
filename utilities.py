from pathlib import Path
from terminal_colors import TerminalColors as tc


class Utilities:
    """Utility helpers for prompt loading, logging, and local file management."""
    
    @property
    def shared_files_path(self) -> Path:
        """Get the path to the shared files directory."""
        return Path(__file__).parent.resolve() / "shared"

    def load_instructions(self, instructions_file: str) -> str:
        """Load an instruction template from the shared/instructions folder."""
        file_path = self.shared_files_path / instructions_file
        with file_path.open("r", encoding="utf-8", errors="ignore") as f:
            return f.read()

    def log_msg_green(self, msg: str) -> None:
        """Print a message in green."""
        print(f"{tc.GREEN}{msg}{tc.RESET}")

    def log_msg_purple(self, msg: str) -> None:
        """Print a message in purple."""
        print(f"{tc.PURPLE}{msg}{tc.RESET}")

    def log_token_blue(self, msg: str) -> None:
        """Print a streamed token in blue."""
        print(f"{tc.BLUE}{msg}{tc.RESET}", end="", flush=True)

    def save_file(self, content: bytes, filename: str) -> Path:
        """Save raw bytes to a local file under shared/files and return its path."""
        folder = self.shared_files_path / "files"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / filename
        with path.open("wb") as f:
            f.write(content)
        self.log_msg_green(f"Saved file to {path}")
        return path

    def save_json(self, data: str, filename: str) -> Path:
        """Save a JSON string to a file under shared/files and return its path."""
        folder = self.shared_files_path / "files"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / filename
        with path.open("w", encoding="utf-8") as f:
            f.write(data)
        self.log_msg_green(f"Saved JSON to {path}")
        return path
