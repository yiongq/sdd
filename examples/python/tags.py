def split_tags(text: str) -> list[str]:
    """Keep the first occurrence of each nonempty, trimmed tag."""
    tags = (part.strip(" \t") for part in text.split(","))
    return list(dict.fromkeys(tag for tag in tags if tag))
