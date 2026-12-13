import unittest

from intelligence_router import classify_task, select_model


class IntelligenceRouterTests(unittest.TestCase):
    def test_explicit_coding_shortcut_wins(self):
        self.assertEqual(classify_task("write a script", "debug"), "coding")

    def test_security_classification(self):
        self.assertEqual(classify_task("راجع ثغرات التطبيق"), "security")

    def test_research_classification(self):
        self.assertEqual(classify_task("ابحث عن مصادر موثوقة"), "research")

    def test_arabic_general_classification(self):
        self.assertEqual(classify_task("اشرح لي مفهوم الطاقة"), "arabic")

    def test_coding_uses_existing_coding_model(self):
        self.assertEqual(
            select_model("اكتب كود Python", None, "general-model", "code-model", {}),
            "code-model",
        )

    def test_specialist_override_is_optional(self):
        self.assertEqual(
            select_model("راجع ثغرات التطبيق", None, "general-model", "code-model",
                         {"AI_SECURITY_MODEL": "security-model"}),
            "security-model",
        )

    def test_missing_specialist_falls_back_to_general(self):
        self.assertEqual(
            select_model("ابحث عن مصادر", None, "general-model", "code-model", {}),
            "general-model",
        )

    def test_explicit_general_uses_general_model(self):
        self.assertEqual(
            select_model("كود Python", "general", "general-model", "code-model", {}),
            "general-model",
        )


if __name__ == "__main__":
    unittest.main()
