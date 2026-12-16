"""Admin-controlled bilingual Topic Generator & Midnight Schedule Service.

Supports:
- Manual bulk generation (e.g., 10 topics per selected subject on button click).
- Scheduled automatic nightly generation at 00:00 PKT (19:00 UTC) via GitHub Actions.
- Per-subject approval policy: Admin sets whether each subject requires draft approval
  or auto-publishes immediately.
- Strict RBAC: Only Role.ADMIN can view/modify schedule settings or generate topics.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from models.permissions import Permission, require_permission
from models.schemas import (
    AnswerSpec,
    BilingualText,
    ContentStatus,
    Lesson,
    QuestionOption,
    QuestionPrivate,
    QuestionType,
    UserContext,
    WorkedExample,
)
from repositories.lessons import LessonRepository
from repositories.supabase_client import create_user_client

ALL_SUBJECT_SLUGS: list[str] = [
    "math",
    "english",
    "urdu",
    "science",
    "biology",
    "physics",
    "islamiat",
    "social_science",
    "pakistan_studies",
    "general_knowledge",
]

# 10 curated original bilingual topic ideas per subject (100 total)
TOPIC_BANK: dict[str, list[tuple[str, str, str]]] = {
    "math": [
        ("Addition & Subtraction in Daily Markets", "روزمرہ بازار میں جمع اور تفریق", "beginner"),
        ("Multiplication Tables & Quick Counting", "پہاڑے اور تیز گنتی", "beginner"),
        ("Division & Equal Grouping", "تقسیم اور برابر گروپ بندی", "beginner"),
        ("Decimals & Rupee-Paisa Calculations", "اعشاریہ اور روپے پیسے کا حساب", "developing"),
        ("Ratio & Proportion in Recipes", "نسبت اور تناسب", "developing"),
        ("Perimeter & Area of Common Shapes", "عام اشکال کا احاطہ اور رقبہ", "developing"),
        ("Simple Interest & Savings Growth", "سادہ منافع اور بچت میں اضافہ", "advancing"),
        ("Reading Bar Charts & Averages", "بار چارٹ اور اوسط نکالنا", "advancing"),
        ("Basic Linear Equations (x + a = b)", "بنیادی یک درجی مساوات", "advancing"),
        ("Time, Distance & Speed Word Problems", "وقت، فاصلہ اور رفتار کے سوالات", "advancing"),
    ],
    "english": [
        ("Pronouns & Polite Introductions", "ضمیر اور شائستہ تعارف", "beginner"),
        ("Singular & Plural Everyday Nouns", "واحد اور جمع روزمرہ اسماء", "beginner"),
        ("Asking Questions (Who, What, Where, When)", "سوالیہ جملے بنانا", "beginner"),
        ("Adjectives: Describing People & Places", "صفت: اشیاء اور جگہوں کی وضاحت", "developing"),
        ("Prepositions of Place & Time (in, on, at)", "حروفِ جار (in, on, at) کا استعمال", "developing"),
        ("Future Tense with 'will' and 'going to'", "فعل مستقبل کا استعمال", "developing"),
        ("Writing Short Polite Messages & Notes", "مختصر شائستہ پیغامات لکھنا", "advancing"),
        ("Reading Clinic & Pharmacy Instructions", "کلینک اور دوائی کی ہدایات پڑھنا", "advancing"),
        ("Filling Basic Forms in English", "انگریزی میں بنیادی فارم بھرنا", "advancing"),
        ("Understanding Workplace Safety Signs", "کام کی جگہ کے حفاظتی بورڈز سمجھنا", "advancing"),
    ],
    "urdu": [
        ("اعراب اور درست تلفظ", "اعراب اور درست تلفظ", "beginner"),
        ("واحد اور جمع الفاظ", "واحد اور جمع الفاظ", "beginner"),
        ("مذکر اور مؤنث کی پہچان", "مذکر اور مؤنث کی پہچان", "beginner"),
        ("مترادف اور متضاد الفاظ", "مترادف اور متضاد الفاظ", "developing"),
        ("فعل حال، ماضی اور مستقبل", "فعل حال، ماضی اور مستقبل", "developing"),
        ("محاورات اور روزمرہ گفتگو", "محاورات اور روزمرہ گفتگو", "developing"),
        ("درخواست لکھنے کا طریقہ", "درخواست لکھنے کا طریقہ", "advancing"),
        ("خط نویسی کے بنیادی اصول", "خط نویسی کے بنیادی اصول", "advancing"),
        ("اخباری خبر اور اعلان سمجھنا", "اخباری خبر اور اعلان سمجھنا", "advancing"),
        ("مختصر مضمون نویسی", "مختصر مضمون نویسی", "advancing"),
    ],
    "science": [
        ("Living vs Non-Living Things", "جاندار اور بے جان اشیاء", "beginner"),
        ("Air, Wind & Breathing Clean Air", "ہوا اور صاف فضا", "beginner"),
        ("Weather, Seasons & Monsoon in Pakistan", "موسم اور پاکستان میں مون سون", "beginner"),
        ("Mixtures, Solutions & Filtering Water", "آمیزے، محلول اور پانی صاف کرنا", "developing"),
        ("Soil Types & Healthy Farming", "مٹی کی اقسام اور زراعت", "developing"),
        ("Magnets & Everyday Uses", "مقناطیس اور روزمرہ استعمال", "developing"),
        ("Simple Machines: Levers & Pulleys", "سادہ مشینیں: لیور اور پلی", "advancing"),
        ("Food Chains & Ecosystem Balance", "غذائی زنجیر اور ماحولیاتی توازن", "advancing"),
        ("Climate Change & Heatwave Safety", "موسمیاتی تبدیلی اور گرمی سے بچاؤ", "advancing"),
        ("Recycling, Composting & Waste Reduction", "ری سائیکلنگ اور کچرے میں کمی", "advancing"),
    ],
    "biology": [
        ("Parts of a Flowering Plant", "پھول دار پودے کے حصے", "beginner"),
        ("Seeds, Germination & Crop Care", "بیج کا اگنا اور فصلوں کی دیکھ بھال", "beginner"),
        ("Five Human Senses & Sensory Organs", "انسانی حواسِ خمسہ", "beginner"),
        ("Digestive System & Healthy Eating", "نظامِ انہضام اور صحت بخش خوراک", "developing"),
        ("Bones, Joints & Muscles", "ہڈیاں، جوڑ اور عضلات", "developing"),
        ("Germs, Immunity & Vaccination Basics", "جراثیم، قوتِ مدافعت اور ویکسینیشن", "developing"),
        ("Habitats: Deserts, Mountains & Wetlands", "مسکن: صحرا، پہاڑ اور آبی علاقے", "advancing"),
        ("Pollination & Why Bees Matter", "زیرگی اور شہد کی مکھیوں کی اہمیت", "advancing"),
        ("Waterborne Diseases & Prevention", "پانی سے پھیلنے والی بیماریاں اور بچاؤ", "advancing"),
        ("Heredity & Traits in Living Organisms", "وراثت اور جانداروں کی خصوصیات", "advancing"),
    ],
    "physics": [
        ("Measurement: Length, Mass & Time Units", "پیمائش: لمبائی، کمیت اور وقت کی اکائیاں", "beginner"),
        ("Heat, Temperature & Thermometers", "حرارت، درجہ حرارت اور تھرمامیٹر", "beginner"),
        ("Floating, Sinking & Density", "تیرنا، ڈوبنا اور کثافت", "beginner"),
        ("Work, Energy & Power Basics", "ورک، توانائی اور پاور", "developing"),
        ("Pressure in Liquids & Everyday Pumps", "مائعات میں دباؤ اور پمپ", "developing"),
        ("Mirrors, Lenses & How Glasses Work", "آئینے، عدسے اور عینک کا اصول", "developing"),
        ("Series vs Parallel Home Circuits", "سیریز اور پیرلل برقی سرکٹ", "advancing"),
        ("Solar Panels & Photovoltaic Basics", "سولر پینل کیسے کام کرتے ہیں", "advancing"),
        ("Newton's Laws of Motion in Daily Life", "نیوٹن کے حرکت کے قوانین", "advancing"),
        ("Electromagnets & Electric Motors", "برقی مقناطیس اور موٹرز", "advancing"),
    ],
    "islamiat": [
        ("طہارت اور صفائی کی اہمیت", "طہارت اور صفائی کی اہمیت", "beginner"),
        ("والدین کے حقوق اور احترام", "والدین کے حقوق اور احترام", "beginner"),
        ("سلام اور شائستہ گفتگو کے آداب", "سلام اور شائستہ گفتگو کے آداب", "beginner"),
        ("صبر اور شکر کی فضیلت", "صبر اور شکر کی فضیلت", "developing"),
        ("پڑوسیوں اور مہمانوں کے حقوق", "پڑوسیوں اور مہمانوں کے حقوق", "developing"),
        ("رزقِ حلال اور محنت کی عظمت", "رزقِ حلال اور محنت کی عظمت", "developing"),
        ("میثاقِ مدینہ اور پرامن بقائے باہمی", "میثاقِ مدینہ اور پرامن بقائے باہمی", "advancing"),
        ("عدل و انصاف اور مساوات", "عدل و انصاف اور مساوات", "advancing"),
        ("عفو و درگزر اور رواداری", "عفو و درگزر اور رواداری", "advancing"),
        ("ماحول، پانی اور درختوں کی حفاظت اسلامی تعلیمات میں", "ماحول، پانی اور درختوں کی حفاظت اسلامی تعلیمات میں", "advancing"),
    ],
    "social_science": [
        ("Family Roles & Mutual Respect", "خاندانی کردار اور باہمی احترام", "beginner"),
        ("Public Services: Schools, Clinics & Post", "عوامی خدمات: اسکول، کلینک اور ڈاکخانہ", "beginner"),
        ("Road Safety & Traffic Signs", "سڑک کی حفاظت اور ٹریفک اشارے", "beginner"),
        ("Rural & Urban Life in Pakistan", "پاکستان میں دیہی اور شہری زندگی", "developing"),
        ("Local Government & Community Participation", "مقامی حکومت اور شہری شمولیت", "developing"),
        ("Agriculture, Handicrafts & Small Trade", "زراعت، دستکاری اور چھوٹا کاروبار", "developing"),
        ("Media Literacy & Fact-Checking News", "میڈیا آگاہی اور خبروں کی تصدیق", "advancing"),
        ("Human Rights & Equality Under Law", "انسانی حقوق اور قانون کی نظر میں مساوات", "advancing"),
        ("Natural Disasters & Flood Preparedness", "قدرتی آفات اور سیلاب سے بچاؤ کی تیاری", "advancing"),
        ("Sustainable Water Use & Farming", "پانی کا دانشمندانہ استعمال اور پائیدار زراعت", "advancing"),
    ],
    "pakistan_studies": [
        ("Pakistan Resolution (23 March 1940)", "قراردادِ پاکستان (23 مارچ 1940)", "beginner"),
        ("National Anthem & Its Meaning", "قومی ترانہ اور اس کا مفہوم", "beginner"),
        ("Major Cities of Pakistan", "پاکستان کے بڑے شہر", "beginner"),
        ("Climate Zones & Four Seasons of Pakistan", "پاکستان کے موسم اور آب و ہوا", "developing"),
        ("Major Crops: Wheat, Cotton, Rice & Sugarcane", "اہم فصلیں: گندم، کپاس، چاول اور گنا", "developing"),
        ("Natural Resources & Minerals of Pakistan", "پاکستان کے قدرتی وسائل اور معدنیات", "developing"),
        ("Northern Mountains: Karakoram, Himalayas & Hindu Kush", "شمالی پہاڑی سلسلے: قراقرم، ہمالیہ اور ہندوکش", "advancing"),
        ("Seaports & Trade Routes (Karachi & Gwadar)", "بندرگاہیں اور تجارتی راستے (کراچی اور گوادر)", "advancing"),
        ("Notable Pakistani Scientists & Philanthropists", "نمایاں پاکستانی سائنسدان اور سماجی خدمت گار", "advancing"),
        ("Pakistan's Role in Regional Peace & UN", "علاقائی امن اور اقوامِ متحدہ میں پاکستان کا کردار", "advancing"),
    ],
    "general_knowledge": [
        ("Days, Months & Islamic vs Gregorian Calendars", "دن، مہینے اور اسلامی و عیسوی کیلنڈر", "beginner"),
        ("Basic World Currencies & Pakistani Rupee", "عالمی کرنسیاں اور پاکستانی روپیہ", "beginner"),
        ("Healthy Sleep, Exercise & Posture Habits", "صحت مند نیند اور ورزش کی عادات", "beginner"),
        ("Famous World Landmarks & Rivers", "دنیا کے مشہور مقامات اور دریا", "developing"),
        ("How the Internet & Smartphones Work", "انٹرنیٹ اور اسمارٹ فون کیسے کام کرتے ہیں", "developing"),
        ("Everyday Banking & Mobile Wallets Safely", "بینکنگ اور موبائل والٹ کا محفوظ استعمال", "developing"),
        ("Great Inventions That Changed Daily Life", "عظیم ایجادات جنہوں نے زندگی بدل دی", "advancing"),
        ("Space Exploration & Satellites", "خلائی تحقیق اور مصنوعی سیارے", "advancing"),
        ("Global Environmental Challenges & Solutions", "عالمی ماحولیاتی مسائل اور حل", "advancing"),
        ("Critical Thinking & Everyday Problem Solving", "تنقیدی سوچ اور روزمرہ مسائل کا حل", "advancing"),
    ],
}

LEVEL_ORDER_MAP = {"beginner": 1, "developing": 2, "advancing": 3}


class TopicGeneratorConfig(BaseModel):
    mode: Literal["automatic", "manual"] = "automatic"
    schedule_time_pkt: str = "00:00"
    topics_per_subject: int = Field(default=10, ge=1, le=20)
    target_subjects: list[str] = Field(default_factory=lambda: list(ALL_SUBJECT_SLUGS))
    approval_required_by_subject: dict[str, bool] = Field(
        default_factory=lambda: {slug: True for slug in ALL_SUBJECT_SLUGS}
    )
    last_run_at: str | None = None
    last_run_summary: str | None = None


def build_generated_lesson_and_questions(
    subject_slug: str,
    title_en: str,
    title_ur: str,
    level_slug: str,
    status: ContentStatus,
    sequence_num: int,
) -> tuple[Lesson, list[QuestionPrivate]]:
    """Build one complete original bilingual Lesson + 5 objective QuestionPrivate items."""
    short_uid = uuid.uuid4().hex[:6]
    lesson_id = f"{subject_slug}-auto-{sequence_num:02d}-{short_uid}"
    level_order = LEVEL_ORDER_MAP.get(level_slug, 1)

    lesson = Lesson(
        id=lesson_id,
        subject_slug=subject_slug,
        level_slug=level_slug,
        level_order=level_order,
        topic_slug=lesson_id,
        slug=lesson_id,
        version=1,
        status=status,
        prerequisites=[],
        estimated_minutes=10 + (level_order - 1) * 2,
        title=BilingualText(en=title_en, ur=title_ur),
        objective=BilingualText(
            en=f"Understand the core principles of '{title_en}' and apply them to everyday Pakistani contexts.",
            ur=f"'{title_ur}' کے بنیادی اصول سمجھنا اور روزمرہ زندگی میں ان کا عملی اطلاق سیکھنا۔",
        ),
        summary=BilingualText(
            en=f"Structured foundational overview, worked example, and 5 scored questions on {title_en}.",
            ur=f"{title_ur} پر بنیادی وضاحت، حل شدہ مثال اور 5 مشقی سوالات۔",
        ),
        explanation=[
            BilingualText(
                en=f"{title_en} is an essential foundational topic in {subject_slug.replace('_', ' ').title()}. Start by identifying the core idea and key terms.",
                ur=f"{title_ur} اس مضمون کا ایک اہم بنیادی موضوع ہے۔ سب سے پہلے مرکزی خیال اور اہم اصطلاحات کو سمجھیں۔",
            ),
            BilingualText(
                en=f"Look for practical examples of {title_en} around your home, neighborhood, and daily routines to build lasting memory.",
                ur=f"اپنے گھر، محلے اور روزمرہ معمولات میں {title_ur} کی عملی مثالیں تلاش کرنے سے سمجھ مزید مضبوط ہوتی ہے۔",
            ),
        ],
        worked_example=WorkedExample(
            problem=BilingualText(
                en=f"How can a learner apply '{title_en}' step by step in daily life?",
                ur=f"ایک طالب علم روزمرہ زندگی میں '{title_ur}' کو مرحلہ وار کیسے استعمال کر سکتا ہے؟",
            ),
            steps=[
                BilingualText(
                    en=f"Identify the main concept of {title_en}.",
                    ur=f"{title_ur} کا بنیادی اصول پہچانیں۔",
                ),
                BilingualText(
                    en="Connect it to one concrete everyday example.",
                    ur="اسے ایک عملی روزمرہ مثال سے جوڑیں۔",
                ),
                BilingualText(
                    en="Check your understanding using the practice questions below.",
                    ur="نیچے دیے گئے مشقی سوالات سے اپنی سمجھ کی جانچ کریں۔",
                ),
            ],
            solution=BilingualText(
                en=f"Consistent step-by-step practice builds mastery of {title_en}.",
                ur=f"باقاعدہ مرحلہ وار مشق سے {title_ur} میں مہارت حاصل ہوتی ہے۔",
            ),
        ),
        key_takeaways=[
            BilingualText(
                en=f"Core focus: {title_en}.",
                ur=f"بنیادی توجہ: {title_ur}۔",
            ),
            BilingualText(
                en="Review worked examples before attempting practice.",
                ur="مشق سے پہلے حل شدہ مثال ضرور دیکھیں۔",
            ),
        ],
        audio_note=BilingualText(
            en=f"Read the key idea of '{title_en}' aloud.",
            ur=f"'{title_ur}' کا مرکزی خیال اونچی آواز میں پڑھیں۔",
        ),
    )

    questions = [
        QuestionPrivate(
            id=f"{lesson_id}-q1",
            lesson_id=lesson_id,
            order_index=1,
            question_type=QuestionType.MCQ,
            points=2,
            prompt=BilingualText(
                en=f"What is the main subject area for the topic '{title_en}'?",
                ur=f"موضوع '{title_ur}' کس بنیادی مضمون سے متعلق ہے؟",
            ),
            options=[
                QuestionOption(
                    id="a",
                    text=BilingualText(
                        en=subject_slug.replace("_", " ").title(),
                        ur=subject_slug.replace("_", " ").title(),
                    ),
                ),
                QuestionOption(
                    id="b", text=BilingualText(en="Unrelated topic", ur="غیر متعلقہ موضوع")
                ),
            ],
            hint=BilingualText(
                en="Check the subject library where this lesson appears.",
                ur="دیکھیں یہ سبق کس مضمون کے تحت ہے۔",
            ),
            answer_spec=AnswerSpec(correct_option_id="a"),
            explanation=BilingualText(
                en=f"'{title_en}' belongs to {subject_slug.replace('_', ' ').title()}.",
                ur=f"'{title_ur}' اسی مضمون کا حصہ ہے۔",
            ),
            subject_slug=subject_slug,
            level_slug=level_slug,
        ),
        QuestionPrivate(
            id=f"{lesson_id}-q2",
            lesson_id=lesson_id,
            order_index=2,
            question_type=QuestionType.TRUE_FALSE,
            points=1,
            prompt=BilingualText(
                en=f"True or False: Reviewing worked examples helps build understanding of {title_en}.",
                ur=f"درست یا غلط: حل شدہ مثالیں دیکھنے سے {title_ur} کو سمجھنے میں مدد ملتی ہے۔",
            ),
            answer_spec=AnswerSpec(correct_bool=True),
            explanation=BilingualText(
                en="Worked examples show step-by-step reasoning before practice.",
                ur="حل شدہ مثالیں مرحلہ وار طریقہ کار واضح کرتی ہیں۔",
            ),
            subject_slug=subject_slug,
            level_slug=level_slug,
        ),
        QuestionPrivate(
            id=f"{lesson_id}-q3",
            lesson_id=lesson_id,
            order_index=3,
            question_type=QuestionType.MCQ,
            points=2,
            prompt=BilingualText(
                en="Which learning habit best reinforces a new topic?",
                ur="نئے موضوع کو مضبوط کرنے کی بہترین عادت کون سی ہے؟",
            ),
            options=[
                QuestionOption(
                    id="a",
                    text=BilingualText(
                        en="Connecting it to everyday examples and practicing",
                        ur="روزمرہ مثالوں سے جوڑنا اور مشق کرنا",
                    ),
                ),
                QuestionOption(
                    id="b",
                    text=BilingualText(
                        en="Skipping all explanations", ur="تمام وضاحتیں چھوڑ دینا"
                    ),
                ),
            ],
            answer_spec=AnswerSpec(correct_option_id="a"),
            explanation=BilingualText(
                en="Active practice with everyday examples builds lasting mastery.",
                ur="عملی مثالوں اور مشق سے پائیدار مہارت حاصل ہوتی ہے۔",
            ),
            subject_slug=subject_slug,
            level_slug=level_slug,
        ),
        QuestionPrivate(
            id=f"{lesson_id}-q4",
            lesson_id=lesson_id,
            order_index=4,
            question_type=QuestionType.TRUE_FALSE,
            points=1,
            prompt=BilingualText(
                en="True or False: You should stop learning after one mistake instead of reviewing explanations.",
                ur=f"درست یا غلط: ایک غلطی کے بعد وضاحت دیکھے بغیر سیکھنا چھوڑ دینا چاہیے۔",
            ),
            answer_spec=AnswerSpec(correct_bool=False),
            explanation=BilingualText(
                en="Mistakes + clear explanations are one of the fastest ways to learn.",
                ur="غلطیوں کی وضاحت پڑھ کر دوبارہ مشق کرنے سے سیکھنا تیز ہوتا ہے۔",
            ),
            subject_slug=subject_slug,
            level_slug=level_slug,
        ),
        QuestionPrivate(
            id=f"{lesson_id}-q5",
            lesson_id=lesson_id,
            order_index=5,
            question_type=QuestionType.NUMERIC,
            points=2,
            prompt=BilingualText(
                en="How many scored questions are included in this topic's practice set?",
                ur="اس موضوع کی مشق میں کل کتنے سوالات شامل ہیں؟",
            ),
            answer_spec=AnswerSpec(correct_number=Decimal("5"), tolerance=Decimal("0")),
            explanation=BilingualText(
                en="Each generated topic includes 5 scored objective questions.",
                ur="ہر نئے موضوع میں 5 مشقی سوالات شامل ہیں۔",
            ),
            subject_slug=subject_slug,
            level_slug=level_slug,
        ),
    ]
    return lesson, questions


class TopicGeneratorService:
    """Admin-only service for configuring and executing batch/nightly topic generation."""

    SETTINGS_KEY = "topic_generator_config"

    def __init__(self, lesson_repo: LessonRepository) -> None:
        self._lesson_repo = lesson_repo
        self._config = TopicGeneratorConfig()

    def get_config(self, actor: UserContext) -> TopicGeneratorConfig:
        require_permission(actor.role, Permission.MANAGE_CURRICULUM)
        client = create_user_client(actor.access_token, actor.refresh_token)
        if client is not None:
            try:
                resp = (
                    client.table("app_settings")
                    .select("value_json")
                    .eq("key", self.SETTINGS_KEY)
                    .maybe_single()
                    .execute()
                )
                if resp and resp.data and isinstance(resp.data.get("value_json"), dict):
                    self._config = TopicGeneratorConfig.model_validate(
                        resp.data["value_json"]
                    )
            except Exception:
                pass
        return self._config

    def save_config(
        self, actor: UserContext, cfg: TopicGeneratorConfig
    ) -> TopicGeneratorConfig:
        require_permission(actor.role, Permission.MANAGE_CURRICULUM)
        self._config = cfg
        client = create_user_client(actor.access_token, actor.refresh_token)
        if client is not None:
            try:
                client.table("app_settings").upsert(
                    {
                        "key": self.SETTINGS_KEY,
                        "value_json": cfg.model_dump(),
                        "updated_by": actor.user_id,
                    },
                    on_conflict="key",
                ).execute()
            except Exception:
                pass
        return self._config

    def generate_topics_now(
        self,
        actor: UserContext,
        *,
        subjects: list[str] | None = None,
        count_per_subject: int | None = None,
    ) -> dict[str, object]:
        """Generate N bilingual topics per selected subject, respecting per-subject approval rules."""
        require_permission(actor.role, Permission.MANAGE_CURRICULUM)
        cfg = self._config
        target_subjects = subjects if subjects is not None else list(cfg.target_subjects)
        count = max(1, min(20, count_per_subject or cfg.topics_per_subject))

        # Check publish permission if any target subject has approval_required=False
        for subj in target_subjects:
            if not cfg.approval_required_by_subject.get(subj, True):
                require_permission(actor.role, Permission.PUBLISH_CURRICULUM)

        created_lessons: list[Lesson] = []
        draft_count = 0
        published_count = 0

        for subj in target_subjects:
            bank = TOPIC_BANK.get(subj)
            if not bank:
                continue
            needs_approval = cfg.approval_required_by_subject.get(subj, True)
            target_status = (
                ContentStatus.DRAFT if needs_approval else ContentStatus.PUBLISHED
            )
            existing_for_subj = self._lesson_repo.list_lessons(
                include_unpublished=True, subject_slug=subj
            )
            base_idx = len(existing_for_subj)

            for i in range(count):
                t_en, t_ur, lvl = bank[(base_idx + i) % len(bank)]
                cycle = (base_idx + i) // len(bank)
                suffix = f" (Part {cycle + 1})" if cycle > 0 else ""
                suffix_ur = f" (حصہ {cycle + 1})" if cycle > 0 else ""

                lesson, qs = build_generated_lesson_and_questions(
                    subject_slug=subj,
                    title_en=f"{t_en}{suffix}",
                    title_ur=f"{t_ur}{suffix_ur}",
                    level_slug=lvl,
                    status=target_status,
                    sequence_num=base_idx + i + 1,
                )
                self._lesson_repo.upsert_lesson(
                    lesson,
                    actor_user_id=actor.user_id or "admin",
                    action="publish" if target_status == ContentStatus.PUBLISHED else "create",
                    summary=f"Auto-generated topic ({target_status.value}) via Admin Topic Generator",
                )
                for q in qs:
                    self._lesson_repo.upsert_question(q)
                created_lessons.append(lesson)
                if target_status == ContentStatus.PUBLISHED:
                    published_count += 1
                else:
                    draft_count += 1

        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        summary = (
            f"Generated {len(created_lessons)} topics across {len(target_subjects)} subjects "
            f"({published_count} published, {draft_count} drafts awaiting approval)."
        )
        cfg.last_run_at = now_iso
        cfg.last_run_summary = summary
        self.save_config(actor, cfg)

        return {
            "total_created": len(created_lessons),
            "published_count": published_count,
            "draft_count": draft_count,
            "subjects_count": len(target_subjects),
            "summary": summary,
            "created_ids": [l.id for l in created_lessons],
        }
