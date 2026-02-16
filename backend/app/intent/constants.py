PROMPT_VERSION = "v6"  # adds new_intent_name + strict short-label enforcement (language-agnostic)

# 1-3 words
# No underscores
# No leading/trailing spaces
# Max 40 chars
# Must NOT start with common descriptive prefixes (customer, user, request, etc.)
LABEL_PATTERN = (
    r"^(?!customer\b)(?!user\b)(?!client\b)"
    r"(?!request\b)(?!requests\b)(?!asking\b)(?!wants\b)(?!would\b)"
    r"[^_\s]+(?: [^_\s]+){0,2}$"
)
LABEL_MAX_CHARS = 40
LABEL_MAX_WORDS = 3
