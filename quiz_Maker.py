import io
import json
import os
from html import escape
from google import genai
from google.genai import types
from pypdf import PdfReader
import streamlit as st

CHAT_MODEL = "gemini-3.5-flash-lite"

LIBYAN_GRADES = [
    "الصف الأول الابتدائي",
    "الصف الثاني الابتدائي",
    "الصف الثالث الابتدائي",
    "الصف الرابع الابتدائي",
    "الصف الخامس الابتدائي",
    "الصف السادس الابتدائي",
    "الصف الأول الإعدادي (السابع)",
    "الصف الثاني الإعدادي (الثامن)",
    "الصف الثالث الإعدادي (التاسع / الشهادة الإعدادية)",
    "الصف الأول الثانوي",
    "الصف الثاني الثانوي",
    "الصف الثالث الثانوي",
    "مرحلة جامعية / عام",
]

GRADE_DRIVE_LINKS = {
    "الصف الأول الابتدائي": "https://drive.google.com/drive/folders/1JXcsJ3CYyirwdqYdHbpHYbjcsXDjESr1?usp=drive_link",
    "الصف الثاني الابتدائي": "https://drive.google.com/drive/folders/1TcIQt8SCOuNkxUnz0xK_VAFr10mmCBvd?usp=drive_link",
    "الصف الثالث الابتدائي": "https://drive.google.com/drive/folders/1dRKIf-xea_HKjPQsg-pQZAC19TJBt0zA?usp=drive_link",
    "الصف الرابع الابتدائي": "https://drive.google.com/drive/folders/1fiBfojms1GWEMcJ-NYQrJsKpGy1e_m7_?usp=drive_link",
    "الصف الخامس الابتدائي": "https://drive.google.com/drive/folders/1FtgQJuUTvRNocu6nuVFWX9t3YrpI8EzX?usp=drive_link",
    "الصف السادس الابتدائي": "https://drive.google.com/drive/folders/17j2CFig4LTX0WPsCOXKjLt1ouphZdoKH?usp=drive_link",
    "الصف الأول الإعدادي (السابع)": "https://drive.google.com/drive/folders/1rN9NXuXMxvNjrZqJAHAcNUAxDgL_-iP2?usp=drive_link",
    "الصف الثاني الإعدادي (الثامن)": "https://drive.google.com/drive/folders/1Bx2kOhkv-czwCkpljBMMDWxoWsYh4vSD?usp=drive_link",
    "الصف الثالث الإعدادي (التاسع / الشهادة الإعدادية)": "https://drive.google.com/drive/folders/1dI18uSgFz4_lQ5YjeOYCIermen-lmFRX?usp=drive_link",
}

LIBYAN_SUBJECTS = [
    "الرياضيات",
    "العلوم",
    "الفيزياء",
    "الكيمياء",
    "الأحياء",
    "اللغة العربية",
    "اللغة الإنجليزية",
    "التاريخ",
    "الجغرافيا",
    "التربية الإسلامية",
    "الحاسوب / تقنية المعلومات",
    "مادة أخرى / جامعية (اكتبيها في العنوان)",
]


def extract_text_from_upload(uploaded_file, specific_page: int | None = None) -> str:
    """استخراج محتوى الدرس من ملف PDF (كل الصفحات أو صفحة محددة) أو TXT."""
    if uploaded_file is None:
        return ""

    file_name = uploaded_file.name.lower()
    raw_bytes = uploaded_file.getvalue()

    if file_name.endswith(".txt"):
        return raw_bytes.decode("utf-8", errors="ignore").strip()

    if file_name.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(raw_bytes))
        total_pages = len(reader.pages)
        if total_pages == 0:
            return ""

        if specific_page is not None:
            if specific_page < 1 or specific_page > total_pages:
                return ""
            page_content = reader.pages[specific_page - 1].extract_text() or ""
            return page_content.strip()

        pages_text = []
        for idx, page in enumerate(reader.pages, start=1):
            page_content = page.extract_text() or ""
            if page_content.strip():
                pages_text.append(f"--- صفحة {idx} ---\n{page_content.strip()}")
        return "\n\n".join(pages_text).strip()

    return ""


def get_image_mime_type(filename: str) -> str:
    """تحديد نوع MIME المناسب للصورة المرفوعة."""
    lower_name = filename.lower()
    if lower_name.endswith(".png"):
        return "image/png"
    if lower_name.endswith(".webp"):
        return "image/webp"
    return "image/jpeg"


def extract_text_from_image(client: genai.Client, uploaded_image) -> str:
    """استخراج محتوى الدرس المكتوب من صورة باستخدام Gemini."""
    if uploaded_image is None:
        return ""

    image_bytes = uploaded_image.getvalue()
    mime_type = get_image_mime_type(uploaded_image.name)

    prompt = (
        "استخرج بدقة جميع العبارات والفقرات الموجودة في هذه الصورة كما هي وبنفس لغتها "
        "(سواء كانت عربية أو ألمانية أو إنجليزية أو غيرها). "
        "حافظ على ترتيب الفقرات والأسطر قدر الإمكان، ولا تضف أي شرح أو تعليق من عندك."
    )

    response = client.models.generate_content(
        model=CHAT_MODEL,
        contents=[
            types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
            prompt,
        ],
    )
    return (response.text or "").strip()


def build_printable_html(title: str, markdown_content: str) -> str:
    """بناء صفحة HTML منسقة للطباعة أو الحفظ كـ PDF مع دعم RTL."""
    safe_title = escape(title or "ورقة اختبار")
    safe_body = escape(markdown_content).replace("\n", "<br>\n")
    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
  <meta charset="utf-8">
  <title>{safe_title}</title>
  <style>
    body {{
      font-family: "Tahoma", "Arial", sans-serif;
      direction: rtl;
      text-align: right;
      margin: 32px;
      line-height: 1.8;
      color: #111827;
    }}
    .sheet {{
      max-width: 820px;
      margin: 0 auto;
    }}
    .print-bar {{
      margin-bottom: 20px;
    }}
    button {{
      padding: 8px 16px;
      font-size: 14px;
      cursor: pointer;
    }}
    @media print {{
      .print-bar {{
        display: none;
      }}
      body {{
        margin: 12px;
      }}
    }}
  </style>
</head>
<body>
  <div class="sheet">
    <div class="print-bar">
      <button onclick="window.print()">طباعة أو حفظ كـ PDF</button>
    </div>
    <div>{safe_body}</div>
  </div>
</body>
</html>
"""


def generate_quiz_sheet(
    client: genai.Client,
    lesson_text: str,
    language: str,
    question_type: str,
    num_questions: int,
    difficulty: str,
    output_mode: str,
    curriculum_meta: dict,
    lesson_title: str = "",
    exam_instructions: str = "",
    focus_notes: str = "",
    points_per_question: int = 1,
    include_summary: bool = False,
    include_hints: bool = False,
    explain_wrong_options: bool = False,
    generate_variant_b: bool = False,
    mix_counts: tuple[int, int, int] | None = None,
) -> str:
    """توليد ورقة اختبار منظمة للمعلم والطالب اعتماداً على محتوى الدرس فقط."""
    total_points = num_questions * points_per_question
    grade_label = curriculum_meta.get("grade", "")
    subject_label = curriculum_meta.get("subject", "")
    edition_label = curriculum_meta.get("edition", "")
    page_label = curriculum_meta.get("page", "")

    meta_parts = []
    if grade_label:
        meta_parts.append(f"الصف / المرحلة: {grade_label}")
    if subject_label:
        meta_parts.append(f"المادة: {subject_label}")
    if edition_label:
        meta_parts.append(f"الطبعة: {edition_label}")
    if page_label:
        meta_parts.append(f"الصفحة: {page_label}")

    header_info = ""
    if meta_parts or lesson_title.strip() or exam_instructions.strip():
        header_info = "أضف في بداية الاختبار ترويسة منظمة تتضمن:\n"
        if meta_parts:
            header_info += f"- بيانات المادة والمرحلة: {' | '.join(meta_parts)}\n"
        header_info += f"- عنوان الدرس / الموضوع: {lesson_title.strip() or 'غير محدد'}\n"
        header_info += (
            f"- الاسم: ............................   التاريخ: .... / .... / 2026   الدرجة الكلية: {total_points}\n"
        )
        if exam_instructions.strip():
            header_info += f"- تعليمات وملاحظات الاختبار: {exam_instructions.strip()}\n"
        header_info += "\n"

    mix_details = ""
    if question_type.startswith("متنوع") and mix_counts is not None:
        mcq_c, tf_c, short_c = mix_counts
        mix_details = (
            f"- توزيع الأسئلة المتنوعة: {mcq_c} اختيار من متعدد، "
            f"{tf_c} صح وخطأ، {short_c} أسئلة قصيرة.\n"
        )

    focus_section = ""
    if focus_notes.strip():
        focus_section = f"- نطاق التركيز أو الاستبعاد المطلوب: {focus_notes.strip()}\n"

    summary_instruction = ""
    if include_summary:
        summary_instruction = (
            "- ابدأ بقسم مختصر بعنوان 'ملخص سريع لأفكار الدرس' يلخص أهم النقاط الواردة في الدرس فقط قبل الأسئلة.\n"
        )

    hints_instruction = ""
    if include_hints:
        hints_instruction = (
            "- أضف تحت كل سؤال سطراً قصيراً بعنوان 'تلميح:' يوجّه الطالب للفكرة دون ذكر الإجابة مباشرة.\n"
        )

    if output_mode == "ورقة الأسئلة للطلاب فقط":
        answer_instruction = (
            "اعرض الأسئلة فقط بشكل مرتب وجاهز للطباعة للطلاب، "
            "ولا تكتب الإجابات الصحيحة أو الشرح في نهاية الورقة."
        )
    else:
        wrong_opt_text = (
            " مع توضيح سبب خطأ الخيارات الأخرى غير الصحيحة إن وجدت."
            if explain_wrong_options
            else "."
        )
        answer_instruction = (
            "بعد نهاية الأسئلة، أضف قسماً منفصلاً بعنوان 'نموذج الإجابة والشرح للمعلّمة' "
            f"يوضح الإجابة الصحيحة لكل سؤال وسبباً مختصراً لصحتها بالاعتماد على الدرس{wrong_opt_text}"
        )

    variant_instruction = ""
    if generate_variant_b:
        variant_instruction = (
            "بعد إنهاء النموذج الأول بالكامل، أنشئ قسماً مستقلاً بعنوان 'نموذج (ب) مكافئ' "
            "بنفس عدد الأسئلة ومستوى الصعوبة وتغطية نفس أفكار الدرس بصياغات مختلفة."
        )

    prompt = f"""أنت مساعد تربوي خبير تساعد معلمة المدرسة والطالب في إعداد أوراق العمل والاختبارات والمراجعة بدقة ووضوح.
اعتمد على محتوى الدرس المرفق فقط دون إضافة معلومات خارجية غير مدعومة به.

الإعدادات المطلوبة:
- لغة الأسئلة: {language}
- نوع الأسئلة: {question_type}
- عدد الأسئلة: {num_questions}
- درجة كل سؤال: {points_per_question}
- مستوى الصعوبة: {difficulty}
{mix_details}{focus_section}
التعليمات التنظيمية:
{header_info}{summary_instruction}- رقّم الأسئلة بوضوح واكتب قيمة الدرجة بجانب كل سؤال (مثلاً: [{points_per_question} د]).
- إذا كان النوع 'اختيار من متعدد' (أو ضمن الأسئلة المتنوعة)، ضع 4 خيارات واضحة لكل سؤال (أ، ب، ج، د).
{hints_instruction}- {answer_instruction}
{variant_instruction}

محتوى الدرس:
{lesson_text}
"""
    response = client.models.generate_content(
        model=CHAT_MODEL,
        contents=prompt,
    )
    return response.text or "لم يتم توليد أي محتوى."


def generate_interactive_practice(
    client: genai.Client,
    lesson_text: str,
    language: str,
    num_questions: int,
    difficulty: str,
    focus_notes: str = "",
) -> list[dict]:
    """توليد أسئلة اختيار من متعدد تفاعلية بصيغة JSON للتدريب الذاتي داخل الصفحة."""
    focus_line = f"نطاق التركيز: {focus_notes.strip()}" if focus_notes.strip() else ""
    prompt = f"""أنشئ {num_questions} سؤال اختيار من متعدد باللغة ({language}) وبمستوى صعوبة ({difficulty}) اعتماداً على محتوى الدرس فقط.
{focus_line}

أعد النتيجة كقائمة JSON فقط دون أي نص إضافي قبلها أو بعدها، بحيث يكون كل عنصر كائناً بالبنية التالية:
{{
  "question": "نص السؤال",
  "options": ["خيار 1", "خيار 2", "خيار 3", "خيار 4"],
  "answer_index": 0,
  "explanation": "شرح مختصر لسبب صحة الإجابة من الدرس"
}}
حيث answer_index هو رقم الخيار الصحيح من 0 إلى 3.

محتوى الدرس:
{lesson_text}
"""
    response = client.models.generate_content(
        model=CHAT_MODEL,
        contents=prompt,
        config={"response_mime_type": "application/json"},
    )
    raw = (response.text or "").strip()
    if raw.startswith("```"):
        lines = raw.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        raw = "\n".join(lines).strip()

    parsed = json.loads(raw)
    if not isinstance(parsed, list):
        return []

    clean_items: list[dict] = []
    for item in parsed:
        if not isinstance(item, dict):
            continue
        q_text = str(item.get("question", "")).strip()
        opts = item.get("options", [])
        if not q_text or not isinstance(opts, list) or len(opts) < 2:
            continue
        clean_opts = [str(o).strip() for o in opts[:4]]
        ans_idx = item.get("answer_index", 0)
        if not isinstance(ans_idx, int) or ans_idx < 0 or ans_idx >= len(clean_opts):
            ans_idx = 0
        clean_items.append(
            {
                "question": q_text,
                "options": clean_opts,
                "answer_index": ans_idx,
                "explanation": str(item.get("explanation", "")).strip(),
            }
        )
    return clean_items


def clear_lesson_text() -> None:
    st.session_state["lesson_input"] = ""
    st.session_state["last_uploaded_key"] = ""
    st.session_state["last_uploaded_image_name"] = ""


def set_quick_questions(count: int) -> None:
    st.session_state["num_questions_slider_v2"] = count


def apply_preset(q_type: str, count: int, diff: str) -> None:
    st.session_state["question_type_select"] = q_type
    st.session_state["num_questions_slider_v2"] = count
    st.session_state["difficulty_select"] = diff


def get_encouragement_message(percentage: float) -> str:
    if percentage >= 90:
        return "ممتاز جداً! إتقان رائع لمحتوى الدرس."
    if percentage >= 70:
        return "أداء جيد جداً! أنت على الطريق الصحيح، وبقليل من المراجعة تصل للكمال."
    if percentage >= 50:
        return "بداية موفقة! راجعي الأسئلة التي أخطأتِ فيها ثم جرّبي إعادتها."
    return "لا بأس، كل محاولة تقرّبكِ أكثر! جرّبي إعادة التدريب على الأسئلة الخاطئة بهدوء."


def main() -> None:
    st.set_page_config(
        page_title="صانع الأسئلة والاختبارات",
        page_icon="📝",
        layout="centered",
    )
    st.markdown(
        """
        <style>
        .stApp, [data-testid="stMarkdownContainer"], .stMarkdown, p, li, ul, ol, h1, h2, h3, h4, label {
            direction: rtl !important;
            text-align: right !important;
        }

        [data-testid="stMarkdownContainer"] ul,
        [data-testid="stMarkdownContainer"] ol {
            padding-right: 1.5rem !important;
            padding-left: 0 !important;
            margin-right: 0 !important;
        }

        input, textarea, select {
            direction: rtl !important;
            text-align: right !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    if "lesson_input" not in st.session_state:
        st.session_state["lesson_input"] = ""
    if "num_questions_slider_v2" not in st.session_state:
        st.session_state["num_questions_slider_v2"] = 10
    if "last_uploaded_key" not in st.session_state:
        st.session_state["last_uploaded_key"] = ""
    if "last_uploaded_image_name" not in st.session_state:
        st.session_state["last_uploaded_image_name"] = ""
    if "interactive_questions" not in st.session_state:
        st.session_state["interactive_questions"] = []
    if "interactive_submitted" not in st.session_state:
        st.session_state["interactive_submitted"] = False
    if "practice_round_id" not in st.session_state:
        st.session_state["practice_round_id"] = 0

    st.title("📝 صانع الأسئلة والاختبارات من الدروس")
    st.caption("أداة شاملة للمعلم والطالب والجامعي: افتحي كتب التعليم الأساسي مباشرة أو ارفعي ملف PDF/TXT أو صورة أو اكتبي محتوى الدرس.")

    api_key = os.environ.get("GEMINI_API_KEY") or st.secrets.get("GEMINI_API_KEY", "")
    if not api_key:
        st.warning("يرجى ضبط متغير البيئة GEMINI_API_KEY قبل توليد الأسئلة.")
        st.stop()

    client = genai.Client(api_key=api_key)

    st.markdown("**بيانات الصف والمادة:**")
    curr_col1, curr_col2, curr_col3, curr_col4 = st.columns([2.1, 2, 1.4, 1.1])
    with curr_col1:
        selected_grade = st.selectbox("الصف / المرحلة", options=LIBYAN_GRADES, index=3)
    with curr_col2:
        selected_subject = st.selectbox("المادة", options=LIBYAN_SUBJECTS)
    with curr_col3:
        selected_edition = st.selectbox("الطبعة", options=["2021 / 2022", "2019 / 2021", "أخرى"])
    with curr_col4:
        page_number = st.number_input("رقم الصفحة", min_value=0, max_value=999, value=0, step=1, help="اكتبي 0 لاستخراج كامل الملف أو رقم صفحة محددة من ملف PDF")

    grade_drive_url = GRADE_DRIVE_LINKS.get(selected_grade)
    if grade_drive_url:
        st.link_button(
            f"📂 فتح مجلد كتب {selected_grade} (التعليم الأساسي 2021 / 2019-2021)",
            url=grade_drive_url,
            use_container_width=True,
        )

    lesson_title = st.text_input(
        "عنوان الدرس / الموضوع (اختياري)",
        placeholder="مثال: الوحدة الثانية - الجهاز الهضمي",
    )

    st.markdown("**قوالب جاهزة سريعة:**")
    p_col1, p_col2, p_col3 = st.columns(3)
    with p_col1:
        st.button(
            "اختبار قصير (10) ⚡",
            on_click=apply_preset,
            args=("اختيار من متعدد", 10, "تقويم الفهم (متوسط)"),
            use_container_width=True,
        )
    with p_col2:
        st.button(
            "مراجعة شاملة (30) 📚",
            on_click=apply_preset,
            args=("متنوع (اختيار من متعدد، صح وخطأ، قصيرة)", 30, "تقويم الفهم (متوسط)"),
            use_container_width=True,
        )
    with p_col3:
        st.button(
            "تحدّي متقدم (15) 🧠",
            on_click=apply_preset,
            args=("اختيار من متعدد", 15, "تحدّي وتفكير (متقدم)"),
            use_container_width=True,
        )

    up_col1, up_col2 = st.columns(2)
    with up_col1:
        uploaded_file = st.file_uploader(
            "ملف الدرس أو الكتاب (PDF أو TXT)",
            type=["pdf", "txt"],
        )
    with up_col2:
        uploaded_image = st.file_uploader(
            "صورة للدرس",
            type=["png", "jpg", "jpeg", "webp"],
        )

    target_page = int(page_number) if int(page_number) > 0 else None
    if uploaded_file is not None:
        upload_key = f"{uploaded_file.name}_p{target_page or 'all'}"
        if upload_key != st.session_state["last_uploaded_key"]:
            extracted_text = extract_text_from_upload(uploaded_file, specific_page=target_page)
            st.session_state["last_uploaded_key"] = upload_key
            if extracted_text:
                st.session_state["lesson_input"] = extracted_text
                page_info = f" (الصفحة {target_page})" if target_page else ""
                st.success(f"تم استخراج المحتوى من الملف: {uploaded_file.name}{page_info}")
            else:
                st.warning("لم يتم العثور على محتوى نصي في الملف أو الصفحة المحددة (قد تكون صفحة مصوّرة أو خارج نطاق الصفحات؛ يمكنكِ رفع صورة للصفحة مباشرة).")

    if uploaded_image is not None and uploaded_image.name != st.session_state["last_uploaded_image_name"]:
        st.session_state["last_uploaded_image_name"] = uploaded_image.name
        with st.spinner("جاري استخراج المحتوى من الصورة..."):
            extracted_img_text = extract_text_from_image(client, uploaded_image)
        if extracted_img_text:
            if st.session_state["lesson_input"].strip():
                st.session_state["lesson_input"] = (
                    f"{st.session_state['lesson_input'].strip()}\n\n{extracted_img_text}"
                )
            else:
                st.session_state["lesson_input"] = extracted_img_text
            st.success(f"تم استخراج المحتوى من الصورة: {uploaded_image.name}")
        else:
            st.warning("لم يتمكن البرنامج من استخراج محتوى واضح من هذه الصورة.")

    text_header_col1, text_header_col2 = st.columns([4, 1])
    with text_header_col1:
        st.markdown("**محتوى الدرس**")
    with text_header_col2:
        st.button("مسح المحتوى 🗑️", on_click=clear_lesson_text, use_container_width=True)

    lesson_text = st.text_area(
        "محتوى الدرس",
        key="lesson_input",
        height=200,
        label_visibility="collapsed",
        placeholder="اكتبي هنا فقرة أو ملخص الدرس أو ارفعي ملفاً أو صورة لاستخراج محتوى الدرس تلقائياً...",
    )

    col1, col2 = st.columns(2)
    with col1:
        language = st.selectbox(
            "لغة الأسئلة",
            options=["العربية", "الإنجليزية (English)", "الألمانية (Deutsch)"],
        )
        question_type = st.selectbox(
            "نوع الأسئلة",
            options=[
                "اختيار من متعدد",
                "صح وخطأ",
                "أسئلة قصيرة",
                "متنوع (اختيار من متعدد، صح وخطأ، قصيرة)",
            ],
            key="question_type_select",
        )
        output_mode = st.selectbox(
            "طريقة عرض النتيجة",
            options=[
                "الأسئلة + نموذج الإجابة للمعلّمة",
                "ورقة الأسئلة للطلاب فقط",
            ],
        )

    with col2:
        num_questions = st.slider(
            "عدد الأسئلة",
            min_value=3,
            max_value=100,
            step=1,
            key="num_questions_slider_v2",
        )
        q_btn1, q_btn2, q_btn3 = st.columns(3)
        with q_btn1:
            st.button("10 أسئلة", on_click=set_quick_questions, args=(10,), use_container_width=True)
        with q_btn2:
            st.button("25 سؤالاً", on_click=set_quick_questions, args=(25,), use_container_width=True)
        with q_btn3:
            st.button("50 سؤالاً", on_click=set_quick_questions, args=(50,), use_container_width=True)

        difficulty = st.selectbox(
            "مستوى الصعوبة",
            options=[
                "مراجعة أساسية (مناسب للمبتدئين)",
                "تقويم الفهم (متوسط)",
                "تحدّي وتفكير (متقدم)",
            ],
            key="difficulty_select",
        )

    mix_counts = None
    if question_type.startswith("متنوع"):
        st.markdown("**توزيع أعداد الأسئلة المتنوعة:**")
        m_col1, m_col2, m_col3 = st.columns(3)
        with m_col1:
            mcq_c = st.number_input("اختيار من متعدد", min_value=0, max_value=100, value=max(1, num_questions // 2), step=1)
        with m_col2:
            tf_c = st.number_input("صح وخطأ", min_value=0, max_value=100, value=max(1, num_questions // 4), step=1)
        with m_col3:
            short_c = st.number_input("أسئلة قصيرة", min_value=0, max_value=100, value=max(0, num_questions - (num_questions // 2) - (num_questions // 4)), step=1)
        mix_counts = (int(mcq_c), int(tf_c), int(short_c))

    with st.expander("خيارات إضافية للمعلم والطالب (الدرجات، التلميحات، الملخص، النموذج ب)"):
        opt_col1, opt_col2 = st.columns(2)
        with opt_col1:
            points_per_question = st.number_input("درجة كل سؤال", min_value=1, max_value=50, value=1, step=1)
            exam_instructions = st.text_input(
                "تعليمات أو ملاحظات الاختبار (اختياري)",
                placeholder="مثال: الزمن 30 دقيقة - أجب عن جميع الأسئلة",
            )
            focus_notes = st.text_input(
                "نطاق التركيز أو الاستبعاد (اختياري)",
                placeholder="مثال: ركّز على التعاريف والمقارنات",
            )
        with opt_col2:
            include_summary = st.checkbox("إضافة ملخص سريع لأفكار الدرس قبل الأسئلة", value=False)
            include_hints = st.checkbox("إضافة تلميحات تساعد الطالب دون حرق الإجابة", value=False)
            explain_wrong_options = st.checkbox("توضيح سبب خطأ الخيارات الأخرى في نموذج الإجابة", value=False)
            generate_variant_b = st.checkbox("توليد نموذج إضافي مكافئ (نموذج ب)", value=False)

    tab_sheet, tab_practice = st.tabs(["📄 ورقة الاختبار والطباعة", "🎯 التدريب التفاعلي للطالب"])

    curriculum_meta = {
        "grade": selected_grade,
        "subject": selected_subject,
        "edition": selected_edition,
        "page": str(int(page_number)) if int(page_number) > 0 else "",
    }

    with tab_sheet:
        if st.button("توليد الاختبار ✨", type="primary", use_container_width=True):
            if not lesson_text.strip():
                st.error("يرجى إدخال محتوى الدرس أو رفع ملف أو صورة أولاً.")
            else:
                with st.spinner("جاري إعداد الأسئلة وتنسيق الورقة..."):
                    result = generate_quiz_sheet(
                        client=client,
                        lesson_text=lesson_text.strip(),
                        language=language,
                        question_type=question_type,
                        num_questions=num_questions,
                        difficulty=difficulty,
                        output_mode=output_mode,
                        curriculum_meta=curriculum_meta,
                        lesson_title=lesson_title,
                        exam_instructions=exam_instructions,
                        focus_notes=focus_notes,
                        points_per_question=int(points_per_question),
                        include_summary=include_summary,
                        include_hints=include_hints,
                        explain_wrong_options=explain_wrong_options,
                        generate_variant_b=generate_variant_b,
                        mix_counts=mix_counts,
                    )
                st.session_state["last_quiz_result"] = result

        if "last_quiz_result" in st.session_state and st.session_state["last_quiz_result"]:
            st.divider()
            st.markdown(st.session_state["last_quiz_result"])
            with st.expander("نسخ سريع للنتيجة 📋"):
                st.code(st.session_state["last_quiz_result"], language=None)
            dl_col1, dl_col2 = st.columns(2)
            base_name = f"اختبار_{selected_subject}_{lesson_title.strip() or 'الدرس'}"
            with dl_col1:
                st.download_button(
                    label="تحميل كملف نصي (.txt) 📥",
                    data=st.session_state["last_quiz_result"],
                    file_name=f"{base_name}.txt",
                    mime="text/plain",
                    use_container_width=True,
                )
            with dl_col2:
                printable_html = build_printable_html(
                    title=lesson_title.strip() or f"اختبار {selected_subject}",
                    markdown_content=st.session_state["last_quiz_result"],
                )
                st.download_button(
                    label="تحميل صفحة جاهزة للطباعة (.html) 🖨️",
                    data=printable_html,
                    file_name=f"{base_name}.html",
                    mime="text/html",
                    use_container_width=True,
                )

    with tab_practice:
        practice_count = st.slider("عدد أسئلة التدريب التفاعلي", min_value=3, max_value=25, value=min(10, num_questions), step=1)
        if st.button("بدء تدريب تفاعلي جديد 🚀", type="primary", use_container_width=True):
            if not lesson_text.strip():
                st.error("يرجى إدخال محتوى الدرس أو رفع ملف أو صورة أولاً.")
            else:
                with st.spinner("جاري تجهيز الأسئلة التفاعلية..."):
                    items = generate_interactive_practice(
                        client=client,
                        lesson_text=lesson_text.strip(),
                        language=language,
                        num_questions=practice_count,
                        difficulty=difficulty,
                        focus_notes=focus_notes,
                    )
                st.session_state["interactive_questions"] = items
                st.session_state["interactive_submitted"] = False
                st.session_state["practice_round_id"] += 1

        q_items = st.session_state.get("interactive_questions", [])
        round_id = st.session_state.get("practice_round_id", 0)
        if q_items:
            st.caption(f"إجمالي الأسئلة في هذه الجولة: {len(q_items)}")
            st.progress(1.0 if st.session_state.get("interactive_submitted") else 0.0)
            user_choices: list[int] = []
            for idx, q in enumerate(q_items):
                st.markdown(f"**السؤال {idx + 1}: {q['question']}**")
                choice = st.radio(
                    f"اختاري الإجابة للسؤال {idx + 1}",
                    options=list(range(len(q["options"]))),
                    format_func=lambda i, opts=q["options"]: opts[i],
                    key=f"practice_q_{round_id}_{idx}",
                )
                user_choices.append(choice)
                st.divider()

            if st.button("تحقق من إجاباتي ✅", use_container_width=True):
                st.session_state["interactive_submitted"] = True

            if st.session_state.get("interactive_submitted"):
                score = sum(1 for i, q in enumerate(q_items) if user_choices[i] == q["answer_index"])
                pct = (score / len(q_items)) * 100 if q_items else 0.0
                st.success(f"نتيجتك: {score} من {len(q_items)} ({pct:.0f}%) — {get_encouragement_message(pct)}")
                wrong_items: list[dict] = []
                for i, q in enumerate(q_items):
                    is_right = user_choices[i] == q["answer_index"]
                    if not is_right:
                        wrong_items.append(q)
                    color = "#15803d" if is_right else "#b91c1c"
                    bg = "#f0fdf4" if is_right else "#fef2f2"
                    status_msg = (
                        "إجابة صحيحة"
                        if is_right
                        else f"إجابة خاطئة — الإجابة الصحيحة: {escape(q['options'][q['answer_index']])}"
                    )
                    expl_html = (
                        f"<div style='color:#374151; font-size:0.9rem; margin-top:4px;'>{escape(q['explanation'])}</div>"
                        if q.get("explanation")
                        else ""
                    )
                    st.markdown(
                        f"<div style='background-color:{bg}; border-right:4px solid {color}; "
                        f"padding:10px 12px; border-radius:6px; margin-bottom:8px;'>"
                        f"<div style='color:{color}; font-weight:700;'>السؤال {i + 1}: {status_msg}</div>"
                        f"{expl_html}</div>",
                        unsafe_allow_html=True,
                    )

                if wrong_items and st.button("أعد تدريبي على الأسئلة الخاطئة فقط 🔁", use_container_width=True):
                    st.session_state["interactive_questions"] = wrong_items
                    st.session_state["interactive_submitted"] = False
                    st.session_state["practice_round_id"] += 1
                    st.rerun()


if __name__ == "__main__":
    main()
