"""Private server-side Feliponetica conversion feature."""
import hmac
import os
import re

import nltk
from flask import (
    Blueprint,
    current_app,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from g2p_en import G2p

feliponetica_bp = Blueprint("feliponetica", __name__)

NLTK_DATA_PATH = os.environ.get("NLTK_DATA_PATH", "/opt/render/nltk_data")
if NLTK_DATA_PATH not in nltk.data.path:
    nltk.data.path.insert(0, NLTK_DATA_PATH)

for _nltk_package in ("averaged_perceptron_tagger_eng", "cmudict"):
    nltk.download(_nltk_package, download_dir=NLTK_DATA_PATH, quiet=True)

# Keep the converter and its pronunciation rules on the server.  Templates and
# browser JavaScript receive only the requested result, never these mappings.
CMU_TO_FELIPONETICA = {
    "AA":"a˂", "AE":"aʰ", "AH":"uʰ", "AO":"a˂", "AW":"au", "AY":"ai",
    "EH":"e", "ER":"r", "EY":"ei", "IH":"iʰ", "IY":"i", "OW":"ou",
    "OY":"oi", "UH":"u", "UW":"uu", "P":"p", "B":"b", "T":"t",
    "D":"d", "K":"k", "G":"g", "F":"f", "V":"v", "TH":"thˢ",
    "DH":"thᶻ", "S":"s", "Z":"z", "SH":"sh", "ZH":"shᶻ", "HH":"j",
    "CH":"ch", "JH":"shᶻ", "M":"m", "N":"n", "NG":"ng", "L":"l",
    "R":"r", "W":"w", "Y":"ll", "DW":"du",
}
CMU_TO_FELIPONETICA_POLLITO = {
    "AA":"a", "AE":"a", "AH":"a", "AO":"a", "AW":"au", "AY":"ai",
    "EH":"e", "ER":"r", "EY":"ei", "IH":"i", "IY":"ii", "OW":"ou",
    "OY":"oi", "UH":"u", "UW":"uu", "P":"p", "B":"b", "T":"t",
    "D":"d", "K":"k", "G":"g", "F":"f", "V":"v", "TH":"t", "DH":"d",
    "S":"s", "Z":"z", "SH":"sh", "ZH":"(shᶻ)", "HH":"j", "CH":"ch",
    "JH":"ch", "M":"m", "N":"n", "NG":"ng", "L":"l", "R":"r", "W":"w", "Y":"y",
}
_g2p = None
_PHONEME_PATTERN = re.compile(r"^[A-Z]+[0-2]?$")
_WORD_PATTERN = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*", re.UNICODE)
_VOWEL_PHONEMES = {"AA", "AE", "AH", "AO", "AW", "AY", "EH", "ER", "EY", "IH", "IY", "OW", "OY", "UH", "UW"}
_VALID_ONSETS = {
    "B", "CH", "D", "DH", "F", "G", "HH", "JH", "K", "L", "M", "N", "P", "R", "S", "SH", "T", "TH", "V", "W", "Y", "Z",
    "BL", "BR", "CL", "CR", "DR", "DW", "FL", "FR", "GL", "GR", "KL", "KR", "PL", "PR", "SK", "SL", "SM", "SN", "SP", "ST", "SW", "THR", "TR", "TW", "SHR", "CHW",
    "SCR", "SHR", "SKR", "SPL", "SPR", "SQU", "STR",
}
_POLLITO_WORD_EXCEPTIONS = {
    "excited": "ek-sai-ted",
    "lunchbox": "lanch-baks",
    "received": "rii-siivd",
    "visual": "vi-(shz)u-ol",
    "quiet": "kua-yet",
    "calm": "kalm",
    "veterinarians": "ve-tr-e-ne-rii-ens",
    "enthusiastically": "in-tuu-zii-a-stik-li",
    "pronounce": "prou-nauns",
    "incomprehensible": "in-kam-pre-jen-sa-bol",
    "worcestershire": "wor-ses-tr-shai-r",
    "choirs": "kua-yors",
    "squirrel": "sku-wrol",
    "phenomena": "fa-na-me-ma",
    "tomato": "tou-mei-tou",
    "tomatoes": "tou-mei-touz",
}

def _converter():
    global _g2p
    if _g2p is None:
        _g2p = G2p()
    return _g2p

def _syllable_starts(phonemes):
    """Return phoneme positions that begin a new syllable in each word."""
    starts = set()
    word_start = 0

    def mark_word(word_end):
        phone_indexes = [index for index in range(word_start, word_end) if _PHONEME_PATTERN.match(phonemes[index])]
        vowel_indexes = [index for index in phone_indexes if re.sub(r"\d", "", phonemes[index]) in _VOWEL_PHONEMES]
        for previous_vowel, next_vowel in zip(vowel_indexes, vowel_indexes[1:]):
            between = [re.sub(r"\d", "", phonemes[index]) for index in phone_indexes if previous_vowel < index < next_vowel]
            onset_length = 0
            for length in range(min(3, len(between)), 0, -1):
                if "".join(between[-length:]) in _VALID_ONSETS:
                    onset_length = length
                    break
            starts.add(next_vowel - onset_length)

    for index, phone in enumerate(phonemes):
        if phone == " " or not _PHONEME_PATTERN.match(phone):
            mark_word(index)
            word_start = index + 1
    mark_word(len(phonemes))
    return starts

def _convert_word_to_feliponetica(word, phoneme_map, pollito_rules=False):
    if pollito_rules and word.casefold() in _POLLITO_WORD_EXCEPTIONS:
        return _POLLITO_WORD_EXCEPTIONS[word.casefold()]

    phonemes = _converter()(word.replace("’", "'"))
    syllable_starts = _syllable_starts(phonemes)
    if pollito_rules:
        for index in range(1, len(phonemes)):
            previous_phone = re.sub(r"\d", "", phonemes[index - 1])
            phone = re.sub(r"\d", "", phonemes[index])
            if phone == "R" and previous_phone in {"IH", "IY", "EH"}:
                syllable_starts.add(index)
    for index, phone in enumerate(phonemes):
        if re.sub(r"\d", "", phone) == "DH":
            previous = [re.sub(r"\d", "", phonemes[position]) for position in (index - 2, index - 1) if position >= 0]
            if previous == ["W", "IH"]:
                phonemes[index] = "TH"

    converted, index = [], 0
    while index < len(phonemes):
        if index in syllable_starts:
            converted.append("-")
        phone = phonemes[index]
        if phone == " ":
            converted.append(" "); index += 1; continue
        if not _PHONEME_PATTERN.match(phone):
            converted.append(phone); index += 1; continue
        raw_phone = phone
        phone = re.sub(r"\d", "", phone)
        raw_next = phonemes[index + 1] if index + 1 < len(phonemes) else ""
        next_phone = re.sub(r"\d", "", phonemes[index + 1]) if index + 1 < len(phonemes) else ""
        after_next = re.sub(r"\d", "", phonemes[index + 2]) if index + 2 < len(phonemes) else ""
        after_after = re.sub(r"\d", "", phonemes[index + 3]) if index + 3 < len(phonemes) else ""
        if pollito_rules and index == 0 and phone == "T" and raw_next == "AH0":
            converted.append("tu"); index += 2; continue
        if raw_phone == "AH0":
            ending = tuple(
                re.sub(r"\d", "", following_phone)
                for following_phone in phonemes[index + 1:]
            )
            if ending in {("N",), ("N", "T"), ("N", "T", "S"), ("N", "D")}:
                converted.append("e"); index += 1; continue
        if (
            pollito_rules
            and phone in {"T", "D"}
            and next_phone == "AH"
            and after_next == "D"
            and index + 2 == len(phonemes) - 1
        ):
            converted.append(("t" if phone == "T" else "d") + "ed")
            index += 3
            continue
        if phone == "Y" and next_phone == "UW" and after_next == "AH" and after_after == "L":
            yuw_spelling = (
                "yu" if index == 0 or index in syllable_starts else "iu"
            ) if pollito_rules else "iu"
            converted.append(yuw_spelling + "ol"); index += 4; continue
        if phone == "Y" and next_phone == "UW" and after_next == "L":
            yuw_spelling = (
                "yu" if index == 0 or index in syllable_starts else "iu"
            ) if pollito_rules else "iu"
            converted.append(yuw_spelling + "ol"); index += 3; continue
        if phone == "Y" and next_phone == "UW":
            yuw_spelling = (
                "yu" if index == 0 or index in syllable_starts else "iu"
            ) if pollito_rules else "iu"
            converted.append(yuw_spelling); index += 2; continue
        if phone == "AO" and next_phone == "R":
            converted.append("or"); index += 2; continue
        if phone == "NG" and next_phone == "K":
            converted.append("nk"); index += 2; continue
        if pollito_rules and phone == "NG" and next_phone == "G":
            converted.append("n"); index += 1; continue
        if phone in {"UW", "IY", "EY", "AY", "OY"} and next_phone == "L":
            converted.append(phoneme_map.get(phone, phone) + "ol"); index += 2; continue
        if pollito_rules and next_phone == "L" and phone in _VOWEL_PHONEMES and phone != "AO":
            following_phone = after_next
            if following_phone not in _VOWEL_PHONEMES:
                if phone == "AH" and phonemes[index].endswith("0"):
                    converted.append("o")
                else:
                    vowel_spelling = phoneme_map.get(phone, phone)
                    converted.append(
                        vowel_spelling
                        if "o" in vowel_spelling
                        else vowel_spelling + "o"
                    )
                index += 1
                continue
        converted.append(phoneme_map.get(phone, phone))
        index += 1
    return "".join(converted)

def _convert_text_to_feliponetica(text, phoneme_map, pollito_rules=False):
    converted, position = [], 0
    matches = list(_WORD_PATTERN.finditer(text))
    words = [match.group() for match in matches]
    pos_tags = [None] * len(words)
    if words and (
        pollito_rules
        or any(word.casefold() in {"live", "wind"} for word in words)
    ):
        pos_tags = [tag for _, tag in nltk.pos_tag(words)]
    for word_index, match in enumerate(matches):
        converted.append(text[position:match.start()])
        word = match.group()
        folded_word = word.casefold()
        if pollito_rules and folded_word == "an":
            if word.isupper():
                converted.append("EN")
            elif word[0].isupper():
                converted.append("En")
            else:
                converted.append("en")
        elif folded_word == "and":
            if word.isupper():
                converted.append("END")
            elif word[0].isupper():
                converted.append("End")
            else:
                converted.append("end")
        elif folded_word == "live":
            converted.append(
                "laiv" if pos_tags[word_index] in {"JJ", "JJR", "JJS", "RB"} else "liv"
            )
        elif folded_word == "wind":
            converted.append(
                "waind"
                if pos_tags[word_index] in {"VB", "VBD", "VBG", "VBN", "VBP", "VBZ"}
                else "wind"
            )
        else:
            converted.append(
                _convert_word_to_feliponetica(word, phoneme_map, pollito_rules)
            )
        position = match.end()
    converted.append(text[position:])
    return "".join(converted)

def convert_to_feliponetica(text, phoneme_map=CMU_TO_FELIPONETICA):
    return _convert_text_to_feliponetica(text, phoneme_map)

def convert_to_feliponetica_pollito(text):
    return _convert_text_to_feliponetica(
        text,
        CMU_TO_FELIPONETICA_POLLITO,
        pollito_rules=True,
    )

def _require_login():
    if "username" not in session or "role" not in session:
        return redirect(url_for("login", next=request.full_path))
    return None

def _require_admin():
    access_error = _require_login()
    if access_error:
        return access_error
    if session.get("role") != "admin":
        return {"error": "Admin access required"}, 403
    return None

def _transcribe_payload(require_admin=False, require_login=True, preserve_whitespace=False):
    if require_login:
        access_error = _require_admin() if require_admin else _require_login()
        if access_error:
            return None, access_error
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return None, (
            jsonify({"error": "Submit transcription details as a JSON object."}),
            400,
        )
    text = payload.get("text", "")
    dialect = payload.get("dialect", "pollito")
    if not isinstance(text, str) or not text.strip():
        return None, ({"error": "text is required"}, 400)
    if not isinstance(dialect, str) or dialect.lower() not in {"pollito", "gallo"}:
        return None, ({"error": "dialect must be pollito or gallo"}, 400)
    text = text if preserve_whitespace else text.strip()
    dialect = dialect.lower()
    converter = convert_to_feliponetica_pollito if dialect == "pollito" else convert_to_feliponetica
    return {"dialect": dialect, "text": text, "result": converter(text)}, None

@feliponetica_bp.route("/feliponetica-ingles", methods=["GET", "POST"])
@feliponetica_bp.route("/feliponetica_ingles", methods=["GET", "POST"])
def feliponetica_ingles():
    access_error = _require_login()
    if access_error:
        return access_error
    pollito_result = gallo_result = None
    pollito_input = gallo_input = ""
    if request.method == "POST":
        dialect = request.form.get("dialect", "pollito")
        text = request.form.get("transcript_text", "").strip()
        if dialect == "gallo":
            gallo_input, gallo_result = text, convert_to_feliponetica(text) if text else None
        else:
            pollito_input, pollito_result = text, convert_to_feliponetica_pollito(text) if text else None
    return render_template("feliponetica_ingles.html", pollito_result=pollito_result, gallo_result=gallo_result, pollito_input=pollito_input, gallo_input=gallo_input)

@feliponetica_bp.post("/api/feliponetica/transcribe")
def feliponetica_transcribe_api():
    result, error = _transcribe_payload(require_admin=True)
    return error or result

@feliponetica_bp.post("/api/feliponetica/word")
def feliponetica_word_api():
    configured_api_key = (
        current_app.config.get("FELIPONETICA_WORD_API_KEY")
        or os.environ.get("FELIPONETICA_WORD_API_KEY")
    )
    if not isinstance(configured_api_key, str) or not configured_api_key:
        return jsonify({"error": "The Word transcription API is not configured."}), 503

    scheme, separator, provided_api_key = request.headers.get(
        "Authorization", ""
    ).partition(" ")
    if (
        not separator
        or scheme.lower() != "bearer"
        or not provided_api_key.isascii()
        or not configured_api_key.isascii()
        or not hmac.compare_digest(provided_api_key, configured_api_key)
    ):
        response = jsonify({"error": "A valid bearer token is required."})
        response.headers["WWW-Authenticate"] = "Bearer"
        return response, 401

    result, error = _transcribe_payload(
        require_login=False,
        preserve_whitespace=True,
    )
    if error:
        return error
    line_break = "" if result["text"].endswith(("\r", "\n")) else "\r\n"
    result["formatted_text"] = (
        f"{result['text']}{line_break}{result['result']}"
    )
    return result

@feliponetica_bp.post("/api/feliponetica/transcribe-page")
def feliponetica_transcribe_page():
    if "username" not in session or "role" not in session:
        return jsonify({"error": "Your session has expired. Please sign in again."}), 401
    result, error = _transcribe_payload(require_login=False)
    return error or result
