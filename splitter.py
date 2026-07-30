"""
한국어 자막 분할 지점 판정

TTS 음성에 자막을 붙일 때, 문장을 어디서 끊어야 읽히는지 판정한다.
글자 수로 자르면 조사·어미가 갈려 읽히지 않으므로 어절 경계 중에서
"끊어도 되는 곳"만 골라낸다.

사용 예:

    from splitter import can_split_at, split_sentence

    words = "체중계 숫자와 잠버릇이 정말 이어지는지 헷갈리셨을 텐데요".split()
    can_split_at(words, 2)   # False — 조사 뒤라 어색
    can_split_at(words, 4)   # True  — 전성어미 뒤

    split_sentence("긴 문장...", max_words=8)
"""

from __future__ import annotations

import re

# ---------------------------------------------------------------------------
# 상수 목록
# ---------------------------------------------------------------------------

# 연결 부사 — 뒷절의 시작이므로 앞줄 끝에 매달지 않는다.
# 이 단어로 시작하는 어절 앞에서 끊는 것은 권장, 뒤에서 끊는 것은 금지.
CONNECTIVE_ADVERBS = (
    "그런데", "그리고", "하지만", "그래서", "다만", "또", "또한",
    "따라서", "그러나", "즉", "물론", "오히려", "심지어",
    "솔직히", "사실", "결국", "특히",
)

# 부사류 — 뒤에 오는 말을 수식하므로 이 단어 뒤에서 끊으면 수식 대상이 사라진다.
ADVERB_LIKE_WORDS = (
    "이제", "여기서", "먼저", "다시", "바로", "정말", "아주",
    "계속", "가장", "훨씬", "조금", "거의", "이미", "아직",
    "함께", "서로", "직접", "반드시", "무조건",
)

# 이 단어들 뒤에서는 끊지 않는다.
NO_SPLIT_AFTER = CONNECTIVE_ADVERBS + ADVERB_LIKE_WORDS

# 보조용언 어간 — 다음 어절이 이것으로 시작하면 앞 어절과 한 덩어리다.
# 예: 눌러 + 버립니다 / 짚어 + 드리겠습니다 / 알아 + 두세요
#
# 주의: 한국어는 어미가 앞 글자에 융합된다. "눌러"는 "눌 + 어"인데
# 문자로는 "러"가 되어 endswith("어") 로 잡히지 않는다.
# 그래서 앞 어절의 어미를 보는 대신 뒤 어절이 보조용언인지를 판정한다.
# 융합형도 함께 넣는다. "버리 + ㅂ니다" → "버립니다" 처럼
# 어미가 어간 끝 글자에 합쳐지면 startswith("버리") 로 잡히지 않는다.
AUXILIARY_VERB_STEMS = (
    "버리", "버립", "버려", "버렸",
    "드리", "드립", "드려", "드렸",
    "주시", "주십", "주세", "주었", "줬",
    "두", "둡", "뒀", "놓", "놉", "놨",
    "보", "봅", "봤", "가", "갑", "갔", "오", "옵", "왔",
    "내", "냅", "냈", "대", "댑", "말", "맙",
    "싶", "있", "지", "집", "졌", "하", "합", "했",
)

# 의존명사 — 이 말로 시작하는 어절은 앞 어절과 분리하지 않는다.
# 예: "수면" + "중 호흡장애" → 갈리면 안 된다
DEPENDENT_NOUN_HEADS = (
    "중", "때", "대로", "만큼", "뿐", "채", "지", "데", "바",
    "등", "및", "간", "내", "외", "상", "하", "전", "후",
    "쪽", "편", "적", "번", "개", "명", "가지", "따름", "터",
)

# 종결어미 — 끊기 가장 좋은 지점
SENTENCE_FINAL_SUFFIXES = (
    "습니다", "니다", "입니다", "예요", "이에요", "에요",
    "나요", "까요", "죠", "네요", "거든요", "잖아요", "더라고요",
)

# 연결어미 — 두 번째로 좋은 지점
CLAUSE_CONNECTIVE_SUFFIXES = (
    "는데", "지만", "니까", "면서", "거나", "든지", "아도", "어도",
    "고도", "라서", "여서", "으면", "면", "려면", "도록", "듯이",
)

# 명사형·관형형 전성어미 — 세 번째
NOMINALIZING_SUFFIXES = (
    "는지", "ㄴ지", "인지", "할지", "되는지", "했는지",
    "기", "음", "함", "됨",
)

# 문장부호로 끝나면 안전한 분할점
BOUNDARY_PUNCTUATION = re.compile(r"[,，;:…]$|\.\.\.$")

# 문장 종결 판정 — 숫자 사이 마침표는 구분자가 아니다.
# ❌ r'[.!?]' 를 쓰면 1.29 가 "1" + "29" 로 갈린다.
SENTENCE_END = re.compile(r"(?<!\d)\.(?!\d)|[!?]")

# 띄어쓰기가 있어도 하나의 개념인 표현.
# 의존명사 규칙으로 대부분 잡히지만, 보조 수단으로 둔다.
COMPOUND_TERMS = (
    "수면 중 호흡장애", "관상동맥 질환", "무호흡 지수",
    "체질량 지수", "대사 증후군", "혈당 지수",
    "약속 시간", "취침 시간", "저녁 식사", "아침 공복",
)


# ---------------------------------------------------------------------------
# 판정 함수
# ---------------------------------------------------------------------------

def _ends_with_any(word: str, suffixes: tuple[str, ...]) -> bool:
    return any(word.endswith(s) for s in suffixes)


def _is_auxiliary_verb(word: str) -> bool:
    """어절이 보조용언인지. '버립니다' → True"""
    return any(word.startswith(stem) for stem in AUXILIARY_VERB_STEMS)


def _starts_with_dependent_noun(word: str) -> bool:
    """어절이 의존명사로 시작하는지. '중 호흡장애' → True"""
    head = word.split()[0] if " " in word else word
    for noun in DEPENDENT_NOUN_HEADS:
        if head == noun or head.startswith(noun):
            # '중'으로 시작하되 '중요'처럼 다른 단어인 경우를 배제
            rest = head[len(noun):]
            if not rest or not rest[0].isalpha():
                return True
            if len(noun) == 1 and rest and rest[0] in "은는이가을를에의도":
                return True
    return False


def _breaks_compound_term(words: list[str], index: int) -> bool:
    """분할이 복합 표현 사전의 항목을 가르는지"""
    joined = " ".join(words)
    left = " ".join(words[:index])
    for term in COMPOUND_TERMS:
        if term not in joined:
            continue
        start = joined.index(term)
        end = start + len(term)
        if start < len(left) < end:
            return True
    return False


def can_split_at(words: list[str], index: int) -> bool:
    """
    words[index-1] 과 words[index] 사이에서 끊어도 되는지 판정.

    index 는 1 이상 len(words)-1 이하.
    """
    if index <= 0 or index >= len(words):
        return False

    prev_word = words[index - 1]
    next_word = words[index]

    # 1. 문장부호로 끝나면 항상 안전
    if BOUNDARY_PUNCTUATION.search(prev_word):
        return True

    # 2. 다음 어절이 의존명사로 시작하면 금지
    #    "수면" ‖ "중 호흡장애" 를 막는다
    if _starts_with_dependent_noun(next_word):
        return False

    # 3. 복합 표현을 가르면 금지
    if _breaks_compound_term(words, index):
        return False

    # 4. 앞 어절이 어미로 끝나면 허용 (권장 지점)
    #    보조용언 검사보다 먼저 본다. "움직이는지"는 전성어미이지
    #    보조용언 선행 어미가 아니다.
    if _ends_with_any(prev_word, SENTENCE_FINAL_SUFFIXES):
        return True
    if _ends_with_any(prev_word, CLAUSE_CONNECTIVE_SUFFIXES):
        return True
    if _ends_with_any(prev_word, NOMINALIZING_SUFFIXES):
        return True

    # 5. 다음 어절이 보조용언이면 금지
    #    "눌러" ‖ "버립니다" 를 막는다
    if _is_auxiliary_verb(next_word):
        return False

    # 6. 앞 어절이 연결 부사·부사류면 금지
    #    "그래서" ‖ "..." / "정말" ‖ "..." 를 막는다
    if prev_word in NO_SPLIT_AFTER:
        return False

    # 7. 그 밖에는 허용하되 우선순위가 낮다
    return True


def split_priority(words: list[str], index: int) -> int:
    """
    분할 지점의 선호도. 클수록 좋다. 0 이면 분할 불가.

    3 — 종결어미 / 문장부호
    2 — 연결어미
    1 — 전성어미
    0 — 분할 금지
    """
    if not can_split_at(words, index):
        return 0

    prev_word = words[index - 1]

    if BOUNDARY_PUNCTUATION.search(prev_word):
        return 3
    if _ends_with_any(prev_word, SENTENCE_FINAL_SUFFIXES):
        return 3
    if _ends_with_any(prev_word, CLAUSE_CONNECTIVE_SUFFIXES):
        return 2
    if _ends_with_any(prev_word, NOMINALIZING_SUFFIXES):
        return 1
    return 1


def split_sentence(
    sentence: str,
    max_words: int = 8,
    max_chars: int = 45,
) -> list[str]:
    """
    문장을 자막 단위로 나눈다.

    글자 수보다 어절 수가 실질 상한이다. 숫자·고유명사가 많으면
    글자 수는 늘어도 어절이 적으면 한눈에 들어온다.

    실측 기준 (1080p, 성인 대상 정보 콘텐츠):
      어절 4~10개, 글자 23~45자
    """
    words = sentence.split()
    if len(words) <= max_words and len(sentence) <= max_chars:
        return [sentence]

    chunks: list[str] = []
    start = 0

    while start < len(words):
        # 상한 안에서 가장 선호도 높은 분할점을 찾는다
        best_index = None
        best_score = 0

        for i in range(start + 1, min(start + max_words + 1, len(words))):
            candidate = " ".join(words[start:i])
            if len(candidate) > max_chars:
                break
            score = split_priority(words, i)
            # 뒤쪽일수록 한 줄을 알차게 쓰므로 동점이면 뒤를 택한다
            if score >= best_score and score > 0:
                best_score = score
                best_index = i

        if best_index is None:
            # 분할 가능한 지점이 없으면 상한까지 그대로 자른다
            best_index = min(start + max_words, len(words))

        chunks.append(" ".join(words[start:best_index]))
        start = best_index

    return chunks


def split_into_sentences(text: str) -> list[str]:
    """
    본문을 문장으로 나눈다.

    숫자 사이 마침표를 문장 끝으로 오인하지 않는다.
    이 처리가 없으면 "1.29킬로그램" 이 "1" + "29킬로그램" 으로 갈리고,
    자막에서 소수점이 공백으로 바뀐다.
    """
    parts = SENTENCE_END.split(text)
    return [p.strip() for p in parts if p and p.strip()]


def verify_numbers_preserved(source: str, subtitles: list[str]) -> bool:
    """
    원본 문장의 숫자 표기가 자막에 그대로 남았는지 확인.

    소수점·쉼표가 사라지면 False. 파이프라인 검증에 넣어 쓴다.
    """
    pattern = re.compile(r"\d+(?:[.,]\d+)?")
    src = pattern.findall(source)
    sub = pattern.findall("".join(subtitles))
    return src == sub
