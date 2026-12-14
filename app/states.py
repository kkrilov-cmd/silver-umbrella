from aiogram.fsm.state import State, StatesGroup


class Registration(StatesGroup):
    full_name = State()
    school_class = State()
    subject = State()
    goal = State()


class TrialBooking(StatesGroup):
    preferred_time = State()


class HomeworkSubmission(StatesGroup):
    answer = State()


class TutorQuestion(StatesGroup):
    text = State()

