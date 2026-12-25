"""The genie grants one wish: it turns any wish into a polite, capitalised sentence."""


def grant(wish: str) -> str:
    wish = " ".join(wish.split())
    if not wish:
        return "Your wish is my command. What is it?"
    return f"Granted: {wish[0].upper()}{wish[1:]}."
