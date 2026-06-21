import shutil


def check_program_available(program_name):
    return shutil.which(program_name) is not None


def get_icon_for_program(program_name):
    icons = {
        "idle": "language-python",
        "pycharm": "puzzle",
        "code": "code-braces",
        "subl": "star",
        "notepad++": "note-edit",
        "firefox": "firefox",
        "chrome": "google-chrome",
        "python": "language-python",
        "java": "language-java",
        "default": "file-document",
    }
    normalized_name = program_name.lower()
    return icons.get(normalized_name, icons["default"])
