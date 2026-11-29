"""Offline language assistance for two people sharing a conversation."""

import re
import unicodedata


TEXT_LIMIT = 400
UNMATCHED_CLARIFICATION = "These are the original words. Use Help me say it if you want to write a question."

_IDIOMS = (
    (r"(?:give|lend) (?:me|us|him|her|them) a hand", "help someone",
     "When you say “{quote},” what help do you mean?"),
    (r"get the ball rolling", "get started", "What should we start with?"),
    (r"(?:(?<=is )|(?<=was )|(?<=be ))a piece of cake", "very easy", "Could you show me the first step?"),
    (r"under the weather", "feeling unwell", ""),
    (r"call it a day", "stop working for today", "Are we stopping now?"),
    (r"take a rain check", "do it another time", ""),
    (r"on the same page", "sharing the same understanding", "Can we check what we agreed to?"),
    (r"^break a leg(?=[.!?]|$)", "good luck, especially before a performance", ""),
    (r"pencil (?:it|that|this) in", "make a plan that could still change", "How firm is that plan?"),
)
_TIMING = re.compile(
    r"\b(?:as soon as (?:you|we) can|as soon as possible|when you get (?:a|the) chance|"
    r"in a (?:bit|while|moment)|at some point|soonish|shortly|asap|soon|later|whenever)\b"
)
_WRAP_UP = re.compile(r"^(?:let's|we should|can we) wrap up soon$")
_TIME_QUESTION = re.compile(
    r"^(?:how soon|how long (?:until|before)|how much (?:longer|time)|"
    r"how many (?:seconds?|minutes?|hours?|days?|weeks?)|(?:by )?what time|"
    r"when (?:am|are|is|was|were|should|will|can|could|would|do|does|did|have|has|must))\b"
)
_OFFER = re.compile(r"^(?:shall we|should we|would you like|do you want)\b")
_DIRECT_REQUEST = re.compile(
    r"^(?:(?:can|could|will|would) you (?:please )?|please )"
    r"(?:bring|carry|check|close|give|help|hold|leave|listen|move|open|read|repeat|"
    r"send|show|switch|tell|turn|wait|write)\b"
)
_CLOCK_CLARIFICATION = re.compile(
    r"\b(?:soon|later|shortly|in a moment)\s*[,–—]\s*(?:at|by)\s+"
    r"(?:noon|midnight|\d{1,2}:[0-5]\d(?:\s*[ap]\.?m\.?)?|\d{1,2}\s*[ap]\.?m\.?)\s*[.!]?$"
)
_SPECIFIC_TIMING = re.compile(
    r"\b(?:noon|midnight|right now|immediately|\d{1,2}:\d{2}|\d{1,2}\s*[ap]\.?m\.?|"
    r"(?:\d+|one|two|three|four|five|ten|fifteen|twenty|thirty) (?:seconds?|minutes?|hours?)|"
    r"(?:after|before) (?:lunch|class|the break)|(?:when|once) (?:the timer|this part|you finish|we finish))\b"
)
_UNRESOLVED_TIMING = re.compile(
    r"\b(?:did(?:n't| not)|has(?:n't| not)|have(?:n't| not)) (?:say|said|specify|specified) when\b"
)
_REFERENCE = re.compile(r"\b(?:over there|that one|the other one|the usual|the next one)\b")
_VAGUE_REQUEST = re.compile(r"\b(?:make it better|tighten it up|tidy up a bit|do better|"
                           r"fix it up|keep it short)\b")
_QUOTATION = re.compile(r'''"[^"\r\n]*"|“[^”\r\n]*”|(?<!\w)'.*?'(?!\w)|(?<!\w)‘.*?’(?!\w)''')
_AMBIGUOUS_SHORT_REPLIES = frozenset(("fine", "okay", "ok", "sure", "maybe", "i guess"))
_GREETING = re.compile(r"(?:hello|hi|hey|good (?:morning|afternoon|evening))(?:[ ,.?!]+(?:hello|hi|hey|there))*[,.?!]*")

_CLEAR_REPLIES = {
    "no": "The speaker said no.",
    "no thanks": "The speaker declined.",
    "no thank you": "The speaker declined.",
    "nope": "The speaker said no.",
    "not today": "The speaker declined for today.",
    "not now": "The speaker declined for now.",
    "stop": "The speaker asked to stop.",
    "please stop": "The speaker asked to stop.",
    "stop please": "The speaker asked to stop.",
    "i don't agree": "The speaker said they disagree.",
    "i don't want to": "The speaker said they do not want to.",
    "yes": "The speaker said yes.",
    "yes please": "The speaker said yes.",
    "yes thanks": "The speaker said yes.",
    "yes thank you": "The speaker said yes.",
}
_INITIAL_NO = re.compile(r"^(?:no|nope)(?:\s*[,!.:–—-]\s*|\s+(?=(?:thanks|thank you)\b))")
_AFTER_NO = re.compile(r"^(?:thanks|thank you|i need|i(?:'d| would) (?:rather|prefer)|(?:can|could) we stop)\b")
_REFUSAL = re.compile(r"^i(?:(?:'d| would) (?:rather|prefer) not| (?:don't|do not) (?:want|consent)|"
                      r"(?:'m| am) not comfortable| (?:won't|will not|(?:can't|cannot) (?:stay|come|go|do it|do that)))\b")
_STOP = re.compile(r"^(?:(?:can|could|would|will) you )?(?:please,? )?(?:stop (?:touching|doing|saying|asking|"
                   r"talking|moving|recording|filming|photographing|listening|the|this|that|it)|"
                   r"(?:don't|do not|not) (?:touch|ask|move|tell|share|"
                   r"record|film|photograph|listen|take|open|use|turn|follow|interrupt)|leave me alone)\b")
_RECORDING_STOP = re.compile(
    r"^(?:(?:(?:can|could|would|will) (?:you|we) )?(?:please,? )?"
    r"(?:stop (?:recording|filming|taping|photographing)|(?:don't|do not|not) (?:record|film|tape|photograph))|"
    r"i (?:don't|do not) (?:consent to (?:being )?|want (?:to be |you to ))"
    r"(?:record(?:ed)?|film(?:ed)?|tap(?:e|ed)|photograph(?:ed)?))\b"
)
_PREVIOUS_OBJECT = re.compile(
    r"^(?:i|we) (?:left|put|placed|packed|found|kept) (?:the|a|an|my|our) "
    r"([\w-]+(?: [\w-]+){0,3}?)(?= (?:by|on|at|near|beside|next to|inside|under|in)\b|$)", re.I
)
_COULD_USE = re.compile(r"\bcould use (?:another|some more|a little)\b")
_INDIRECT = {
    "it's loud in here": ("describing the noise", "asking for a change",
                          "Would you like me to change something about the noise?"),
    "it's cold in here": ("describing the temperature", "asking for a change",
                          "Would you like me to change something about the temperature?"),
    "it's getting late": ("noticing the time", "suggesting we finish",
                          "Are you suggesting we stop for now?"),
    "i'm thirsty": ("saying they are thirsty", "asking for a drink", "Would you like a drink?"),
}
_EXPRESS_FRAGMENTS = {
    "break": "I'd like a break.",
    "need a break": "I need a break.",
    "more time": "I need more time.",
    "help": "I need help.",
    "need help": "I need help.",
    "want water": "I want water.",
    "water": "I'd like water.",
    "too loud": "It's too loud.",
    "too bright": "It's too bright.",
    "loud": "It's loud.",
    "want finish": "I want to finish.",
    "want to finish": "I want to finish.",
    "finish": "Can we talk about finishing?",
    "uncomfortable": "I'm uncomfortable.",
    "quieter place": "I'd like a quieter place.",
    "something else": "I'd like something else.",
    "i'm okay": "I'm okay.",
}
_FRAGMENT_BREAK = re.compile(r"\.(?=\s|$)|[\r\n]+")
_FIRST_PERSON_FRAGMENT = re.compile(r"(?:need|want|would like)(?=\s+\S)", re.IGNORECASE)


def _validated(value, name, *, required=False):
    if not isinstance(value, str) or len(value) > TEXT_LIMIT or (required and not value.strip()):
        raise ValueError(f"Enter {'1' if required else '0'} to {TEXT_LIMIT} characters for {name}.")
    if any(unicodedata.category(char) in ("Cc", "Cs") and char not in "\t\n\r" for char in value):
        raise ValueError(f"Use text characters for {name}.")
    return value


def _normalize(text):
    return " ".join(text.casefold().replace("’", "'").split())


def _direct_reply(text):
    if recording_refusal(text):
        return "The speaker asked to stop recording."
    reply = _CLEAR_REPLIES.get(text.rstrip(".!").strip().replace(",", ""))
    if reply:
        return reply
    if opening := _INITIAL_NO.match(text):
        text = text[opening.end():]
        if reply := _CLEAR_REPLIES.get(text.rstrip(".!")):
            return reply
        if _AFTER_NO.match(text):
            return "The speaker expressed a refusal or a limit."
    if _REFUSAL.match(text):
        return "The speaker expressed a refusal or a limit."
    if _STOP.match(text):
        return "The speaker asked for something to stop or be avoided."
    return ""


def recording_refusal(source):
    return any(_RECORDING_STOP.match(_INITIAL_NO.sub("", _normalize(part), count=1))
               for part in re.split(r"(?<=[.!?])\s+|[\r\n]+", source))


def clear_reply(source):
    return bool(_direct_reply(_normalize(source)))


def is_ambiguous_short_reply(source):
    replies = re.split(r"[.,!;]+", _normalize(source).rstrip(".!"))
    return all(reply.strip() in _AMBIGUOUS_SHORT_REPLIES for reply in replies)


def is_greeting(source):
    return _GREETING.fullmatch(_normalize(source)) is not None


def timing_is_open(source, feedback):
    spoken = _normalize(_QUOTATION.sub(" … ", source))
    explanation = _normalize(feedback)
    return bool(_TIMING.search(spoken)) and not _SPECIFIC_TIMING.search(spoken) and (
        bool(_UNRESOLVED_TIMING.search(explanation)) or not _SPECIFIC_TIMING.search(explanation)
    )


def _clarify(source, context):
    text = _normalize(source)
    phrase = text.rstrip(".!").strip()
    if reply := _direct_reply(text):
        return reply, ""
    if is_greeting(text):
        return "They’re saying hello.", ""
    if _WRAP_UP.fullmatch(phrase.rstrip("?")):
        return ("“Wrap up” means finish. “Soon” leaves the stopping time open.",
                "Should I stop now or finish this part?")
    if text.endswith("?") and _TIME_QUESTION.match(text):
        return "The speaker is asking about timing.", ""
    spoken = _normalize(_QUOTATION.sub(" … ", source))
    timing = None if _CLOCK_CLARIFICATION.search(spoken) else _TIMING.search(spoken)
    for idiom, meaning, question in _IDIOMS:
        match = re.search(rf"\b(?:{idiom})\b", spoken)
        if match:
            quote = match.group()
            explanation = f"“{quote}” often means {meaning}."
            if question and timing:
                term = timing.group()
                return (f"{explanation} “{term}” leaves the timing open.",
                        f"Is there a time I should aim for when you say “{term}”?")
            return explanation, question.format(quote=quote)
    if timing:
        term = timing.group()
        request = _DIRECT_REQUEST.match(spoken)
        previous = " ".join(context.split()).rstrip(".!?")
        # Resolve only a single direct object from a simple preceding turn.
        if request and re.match(r" it\b", spoken[request.end():]) and not re.search(r"\b(?:and|or)\b|[.,;!?]", previous, re.I):
            if antecedent := _PREVIOUS_OBJECT.match(previous):
                name = antecedent[1]
                action = request.group().rsplit(maxsplit=1)[-1]
                return f"“It” may refer to the {name}.", f"When would you like me to {action} the {name}?"
        if term == "whenever":
            return f"“{term}” can leave the time open.", f"Would any time work when you say “{term}”?"
        if term.startswith("when you get "):
            return f"“{term}” leaves the deadline open.", "Is there a time I should aim for?"
        return f"“{term}” can leave the time open.", f"What time do you mean by “{term}”?"
    indirect = _INDIRECT.get(re.sub(r"^it is ", "it's ", phrase.rstrip("?")))
    if indirect:
        observation, request, question = indirect
        return f"The speaker could be {observation} or {request}.", question
    if is_ambiguous_short_reply(text):
        if _OFFER.match(_normalize(context)) and context.strip().endswith("?"):
            return ("This short reply leaves the answer to the offer open.",
                    "Would you like to go ahead, wait, or skip it?")
        return "This short reply may leave the next step open.", ""
    if _REFERENCE.search(spoken):
        return ("The wording refers to something that may be clearer in person.",
                "Can you show me exactly what you mean?")
    if _VAGUE_REQUEST.search(spoken):
        return "The request leaves the first step open.", "What's one specific change you'd like?"
    if not text.endswith("?") and _COULD_USE.search(spoken):
        return "The speaker may be asking for something that would help.", "What change would help?"
    if text.endswith("?") and _OFFER.match(text):
        return "The speaker is asking what you’d like to do.", ""
    if _DIRECT_REQUEST.match(text):
        return "The speaker is asking about the action in the original message.", ""
    return UNMATCHED_CLARIFICATION, ""


def _expand_fragment(part):
    known = _EXPRESS_FRAGMENTS.get(_normalize(part))
    if known:
        return known
    if starter := _FIRST_PERSON_FRAGMENT.match(part):
        return f"I {starter.group().lower()}{part[starter.end():]}."
    return None


def _express(source, context):
    if context.strip():
        return "This draft uses the words you added. Your original is available too.", context.strip()

    text = source.strip()
    if "?" not in text and "!" not in text:
        parts = (part.strip() for part in _FRAGMENT_BREAK.split(text))
        expansions = [_expand_fragment(part) for part in parts if part]
        if expansions and all(expansions):
            draft = " ".join(expansions)
            if len(draft) <= TEXT_LIMIT:
                return "Here’s one way to put your words into a message.", draft
    return "Here are your original words, ready to edit or share.", text


def assist(mode, text, context=""):
    """Return the original text, an explanation, and an optional editable draft.

    In clarify mode, context is what the other person was responding to.
    In express mode, context is additional wording supplied by the author.
    """
    if mode not in ("clarify", "express"):
        raise ValueError("Choose Make it clearer or Help me say it.")
    source = _validated(text, "the message", required=True)
    context = _validated(context, "context")
    explanation, draft = _clarify(source, context) if mode == "clarify" else _express(source, context)
    return {"source": source, "explanation": explanation, "draft": draft}
