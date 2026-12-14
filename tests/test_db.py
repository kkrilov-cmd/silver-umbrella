import tempfile
import unittest
from pathlib import Path

from app.db import Database


class DatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db = Database(str(Path(self.temp_dir.name) / "test.sqlite3"))
        self.db.initialize()

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_user_registration_and_update(self) -> None:
        self.db.upsert_user(10, "student", "Иван Иванов", "11", "История", "ЕГЭ")
        user = self.db.get_user(10)
        self.assertEqual(user["full_name"], "Иван Иванов")
        self.assertEqual(user["subject"], "История")

        self.db.upsert_user(
            10, "student", "Иван Иванов", "11", "Обществознание", "ЕГЭ"
        )
        updated = self.db.get_user(10)
        self.assertEqual(updated["subject"], "Обществознание")

    def test_trial_homework_submission_and_question(self) -> None:
        self.db.upsert_user(20, None, "Анна", "9", "Обществознание", "ОГЭ")
        request_id = self.db.create_trial_request(20, "Среда после 18:00")
        homework_id = self.db.add_homework(
            "Обществознание", "Тестовая работа", "Ответьте на вопросы преподавателя"
        )
        submission_id = self.db.create_submission(
            homework_id, 20, "text", "Ответ ученика"
        )
        question_id = self.db.create_question(20, "Когда следующее занятие?")

        self.assertGreater(request_id, 0)
        self.assertGreater(submission_id, 0)
        self.assertGreater(question_id, 0)
        self.assertEqual(len(self.db.list_homework("Обществознание")), 1)
        self.assertEqual(self.db.counts()["submissions"], 1)

    def test_materials_include_common_items(self) -> None:
        self.db.add_material("Все предметы", "Памятка", "Общие правила")
        self.db.add_material("История", "Хронология", "Материал по истории")
        self.assertEqual(len(self.db.list_materials("История")), 2)
        self.assertEqual(len(self.db.list_materials("Обществознание")), 1)


if __name__ == "__main__":
    unittest.main()

