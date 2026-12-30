from pathlib import Path
import json


def save_dict_json(data: dict, file_path: str) -> None:
    """
    Save a dictionary to a JSON file.

    Args:
        data: Dictionary to save.
        file_path: Destination path for the JSON file.
    """
    path = Path(file_path)

    #Create parent directories if they don't exist
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as file:
      json.dump(data, file, indent=4, ensure_ascii=False)

    print(f"Dictionary successfully saved to: {path}")