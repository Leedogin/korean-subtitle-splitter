"""
splitter 테스트 — 실제 운영에서 겪은 사례로 구성

각 테스트는 실전에서 한 번씩 문제가 됐던 케이스다.
새 규칙을 추가할 때 이 테스트가 통과하는지 확인하면 회귀를 막을 수 있다.
"""

import unittest

from splitter import (
    can_split_at,
    split_into_sentences,
    split_priority,
    split_sentence,
    verify_numbers_preserved,
)


class TestDependentNoun(unittest.TestCase):
    """의존명사 앞에서 끊으면 복합 표현이 갈린다"""

    def test_수면_중_호흡장애가_갈리지_않는다(self):
        # 실제 사례: "…불면과 수면" / "중 호흡장애 코골이가…"
        words = "불면과 수면 중 호흡장애 코골이가 나타났습니다".split()
        # "수면" 다음(index 2)에서 끊으면 안 된다
        self.assertFalse(can_split_at(words, 2))

    def test_때_앞에서_끊지_않는다(self):
        words = "누웠을 때 목 안 숨길이 좁아집니다".split()
        self.assertFalse(can_split_at(words, 1))

    def test_만큼_앞에서_끊지_않는다(self):
        words = "생각한 만큼 효과가 크지 않았습니다".split()
        self.assertFalse(can_split_at(words, 1))

    def test_중요는_의존명사가_아니다(self):
        # "중"으로 시작하지만 다른 단어인 경우
        words = "여기서 중요한 건 순서입니다".split()
        # '중요한' 앞에서 끊는 것 자체는 허용돼야 한다
        # (다만 '여기서'가 부사류라 다른 이유로 막힌다)
        self.assertFalse(can_split_at(words, 1))  # 부사류 뒤
        words2 = "말씀드린 중요한 조건이 있습니다".split()
        self.assertTrue(can_split_at(words2, 1))


class TestAuxiliaryVerb(unittest.TestCase):
    """보조용언은 본용언과 한 덩어리"""

    def test_눌러_버립니다가_갈리지_않는다(self):
        words = "그 조직이 기도를 눌러 버립니다".split()
        self.assertFalse(can_split_at(words, 4))

    def test_짚어_드리겠습니다가_갈리지_않는다(self):
        words = "오늘부터 뭘 해볼지까지 짚어 드리겠습니다".split()
        self.assertFalse(can_split_at(words, 4))

    def test_알아_두세요가_갈리지_않는다(self):
        words = "이것부터 알아 두세요".split()
        self.assertFalse(can_split_at(words, 2))


class TestConnectiveAdverb(unittest.TestCase):
    """연결어는 뒷절의 시작 — 앞줄 끝에 매달지 않는다"""

    def test_그래서_뒤에서_끊지_않는다(self):
        words = "그래서 바로 누워 자거나 술을 마신 날 소리가 커집니다".split()
        self.assertFalse(can_split_at(words, 1))

    def test_다만_뒤에서_끊지_않는다(self):
        words = "다만 어린이 연구에서는 효과가 없었습니다".split()
        self.assertFalse(can_split_at(words, 1))

    def test_부사_뒤에서_끊지_않는다(self):
        words = "체중계 숫자와 잠버릇이 정말 이어지는지 헷갈립니다".split()
        # '정말' 뒤에서 끊으면 수식 대상이 사라진다
        self.assertFalse(can_split_at(words, 4))


class TestSplitPriority(unittest.TestCase):
    """분할 지점 선호도"""

    def test_종결어미가_가장_높다(self):
        words = "코골이는 소리 문제가 아닙니다 누웠을 때".split()
        self.assertEqual(split_priority(words, 4), 3)

    def test_연결어미는_중간(self):
        words = "밤마다 코를 곤다는 말을 듣고도 살이".split()
        self.assertEqual(split_priority(words, 5), 2)

    def test_전성어미는_낮다(self):
        words = "체중이 왜 같이 움직이는지 그리고".split()
        self.assertEqual(split_priority(words, 4), 1)

    def test_금지_지점은_영(self):
        words = "불면과 수면 중 호흡장애".split()
        self.assertEqual(split_priority(words, 2), 0)


class TestNumberHandling(unittest.TestCase):
    """숫자 사이 마침표는 문장 구분자가 아니다"""

    def test_소수점이_문장을_나누지_않는다(self):
        text = "고혈압 위험은 1.32배였습니다. 네 번 이상이면 1.42배입니다."
        sentences = split_into_sentences(text)
        self.assertEqual(len(sentences), 2)
        self.assertIn("1.32", sentences[0])
        self.assertIn("1.42", sentences[1])

    def test_소수점_여러개(self):
        text = "체중은 4.56킬로그램 줄었고 신뢰구간은 6.23에서 2.83이었습니다."
        sentences = split_into_sentences(text)
        self.assertEqual(len(sentences), 1)
        for n in ("4.56", "6.23", "2.83"):
            self.assertIn(n, sentences[0])

    def test_숫자_보존_검증(self):
        source = "코를 고는 사람의 고혈압 위험은 1.32배였고 네 번 이상이면 1.42배였습니다"
        good = [
            "코를 고는 사람의 고혈압 위험은 1.32배였고",
            "네 번 이상이면 1.42배였습니다",
        ]
        bad = [
            "코를 고는 사람의 고혈압 위험은 1 32배였고",
            "네 번 이상이면 1 42배였습니다",
        ]
        self.assertTrue(verify_numbers_preserved(source, good))
        self.assertFalse(verify_numbers_preserved(source, bad))


class TestSplitSentence(unittest.TestCase):
    """실제 문장 분할"""

    def test_짧은_문장은_그대로(self):
        s = "코골이는 소리 문제가 아닙니다"
        self.assertEqual(split_sentence(s), [s])

    def test_긴_문장은_어미에서_나뉜다(self):
        s = (
            "2021년 메타분석에서 코를 고는 사람의 고혈압 위험은 1.32배였고 "
            "일주일에 네 번 이상 곤다면 1.42배였습니다"
        )
        chunks = split_sentence(s, max_words=8, max_chars=45)
        self.assertGreaterEqual(len(chunks), 2)
        # 첫 조각이 연결어미로 끝나야 자연스럽다
        self.assertTrue(chunks[0].endswith("였고"))

    def test_어절_상한을_넘지_않는다(self):
        s = "그래서 바로 누워 자거나 술을 마신 날 소리가 더 커지고 아침에 목이 마릅니다"
        chunks = split_sentence(s, max_words=8)
        for c in chunks:
            self.assertLessEqual(len(c.split()), 8)

    def test_복합표현이_갈리지_않는다(self):
        s = "알레르기 비염이 있는 사람에게 불면과 수면 중 호흡장애 코골이가 더 자주 나타났습니다"
        chunks = split_sentence(s, max_words=7)
        joined = " ‖ ".join(chunks)
        self.assertNotIn("수면 ‖ 중", joined)


class TestRealSamples(unittest.TestCase):
    """실제 생성된 자막 73개 중 앞부분 — 전부 통과해야 한다"""

    SAMPLES = [
        "밤마다 코를 곤다는 말을 듣고도",
        "살이 좀 쪄서 그런가 하고 넘기고 계셨나요?",
        "체중계 숫자와 잠버릇이 정말 이어지는지 헷갈리셨을 텐데요",
        "오늘은 코골이와 체중이 왜 같이 움직이는지",
        "그리고 오늘부터 뭘 해볼지까지 짚어드리겠습니다",
        "코골이는 소리 문제가 아닙니다",
        "누웠을 때 목 안 숨길이 반복해서 좁아진다는 신호입니다",
        "목둘레와 배 주변 살이 늘면 그 조직이 기도를 눌러버립니다",
        "그래서 바로 누워 자거나 술을 마신 날 소리가 더 커집니다",
        "목 근육 힘이 풀리고 혀가 뒤로 밀리기 때문입니다",
    ]

    def test_실측_범위_안에_있다(self):
        for s in self.SAMPLES:
            with self.subTest(s=s):
                self.assertLessEqual(len(s), 45, "글자 수 상한")
                self.assertLessEqual(len(s.split()), 10, "어절 수 상한")
                self.assertGreaterEqual(len(s.split()), 4, "어절 수 하한")

    def test_더_나누지_않아도_된다(self):
        for s in self.SAMPLES:
            with self.subTest(s=s):
                self.assertEqual(split_sentence(s, max_words=10, max_chars=45), [s])


if __name__ == "__main__":
    unittest.main(verbosity=2)
