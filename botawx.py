import telebot
from telebot import types
import sqlite3
from datetime import datetime
import threading
import time

# ==========================================
# 1. الإعدادات (Config) - ضع بياناتك هنا ⚠️
# ==========================================
BOT_TOKEN = "8888830747:AAHQ-hgpxFynp-uEYX1uoqujeM9CXsm7eiU"
ADMIN_GROUP_ID = -1004273788232  # ضع أيدي جروب الإدارة هنا (يبدأ بـ -100)
ADMIN_IDS = [6474888099]  # ضع أيديهات الأدمنز هنا مفصولة بفاصلة

bot = telebot.TeleBot(BOT_TOKEN)

# ==========================================
# 2. إدارة الحالة (State Management)
# ==========================================
USER_STATE = {}
USER_DATA = {}

# ==========================================
# 3. قاعدة البيانات (Database Setup)
# ==========================================
DB_NAME = "bot_database.db"
db_lock = threading.Lock()

def execute_query(query, params=(), fetch=False, fetchall=False, commit=False):
    with db_lock:
        conn = sqlite3.connect(DB_NAME, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(query, params)
        result = None
        if fetch:
            result = cursor.fetchone()
        elif fetchall:
            result = cursor.fetchall()
        if commit:
            conn.commit()
            result = cursor.lastrowid
        conn.close()
        return result

def init_db():
    queries = [
        """CREATE TABLE IF NOT EXISTS users (
            telegram_id INTEGER PRIMARY KEY,
            username TEXT,
            full_name TEXT,
            phone TEXT,
            registration_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_vip INTEGER DEFAULT 0,
            vip_content_type TEXT,
            vip_binding_type TEXT,
            vip_lectures_count INTEGER,
            vip_notes TEXT
        )""",
        """CREATE TABLE IF NOT EXISTS weeks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE,
            is_open INTEGER DEFAULT 1,
            has_options INTEGER DEFAULT 1
        )""",
        """CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            week_id INTEGER,
            content_type TEXT,
            lectures_count INTEGER,
            binding_type TEXT,
            notes TEXT,
            admin_message_id INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )"""
    ]
    for q in queries:
        execute_query(q, commit=True)
        
    alters = [
        "ALTER TABLE weeks ADD COLUMN has_options INTEGER DEFAULT 1",
        "ALTER TABLE orders ADD COLUMN binding_type TEXT",
        "ALTER TABLE orders ADD COLUMN notes TEXT",
        "ALTER TABLE orders ADD COLUMN content_type TEXT",
        "ALTER TABLE users ADD COLUMN is_vip INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN vip_content_type TEXT",
        "ALTER TABLE users ADD COLUMN vip_binding_type TEXT",
        "ALTER TABLE users ADD COLUMN vip_lectures_count INTEGER",
        "ALTER TABLE users ADD COLUMN vip_notes TEXT"
    ]
    for alt in alters:
        try: execute_query(alt, commit=True)
        except: pass

init_db()

# ==========================================
# 4. لوحات المفاتيح (Keyboards)
# ==========================================
def get_contact_keyboard():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    markup.add(types.KeyboardButton("📱 مشاركة رقم الهاتف", request_contact=True))
    return markup

def get_main_menu_keyboard():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row(types.KeyboardButton("📚 حجز جديد"), types.KeyboardButton("📋 طلباتي"))
    markup.row(types.KeyboardButton("👑 اشتراك الترم الكامل"))
    markup.row(types.KeyboardButton("📞 التواصل مع الإدارة"))
    return markup

def get_weeks_keyboard(weeks):
    markup = types.InlineKeyboardMarkup()
    for w in weeks:
        markup.add(types.InlineKeyboardButton(text=w['name'], callback_data=f"week_{w['id']}"))
    return markup

def get_content_type_keyboard():
    markup = types.InlineKeyboardMarkup()
    markup.row(
        types.InlineKeyboardButton("📝 محاضرات", callback_data="content_محاضرات"),
        types.InlineKeyboardButton("🔬 سكاشن", callback_data="content_سكاشن")
    )
    markup.add(types.InlineKeyboardButton("📝🔬 محاضرات وسكاشن", callback_data="content_محاضرات وسكاشن"))
    return markup

def get_binding_type_keyboard():
    markup = types.InlineKeyboardMarkup()
    markup.row(
        types.InlineKeyboardButton("عادي", callback_data="bind_عادي"),
        types.InlineKeyboardButton("متكعب", callback_data="bind_متكعب")
    )
    return markup

def get_confirmation_keyboard(vip=False):
    markup = types.InlineKeyboardMarkup()
    prefix = "vipconfirm" if vip else "confirm"
    markup.row(
        types.InlineKeyboardButton("✅ تأكيد", callback_data=f"{prefix}_yes"),
        types.InlineKeyboardButton("❌ إلغاء", callback_data=f"{prefix}_no")
    )
    return markup

def get_my_orders_keyboard(orders):
    markup = types.InlineKeyboardMarkup()
    for o in orders:
        markup.add(types.InlineKeyboardButton(f"📦 #{o['id'] + 1000} - {o['week_name']}", callback_data=f"view_order_{o['id']}"))
    return markup

def get_order_actions_keyboard(order_id):
    markup = types.InlineKeyboardMarkup()
    markup.row(
        types.InlineKeyboardButton("✏️ تعديل العدد", callback_data=f"edit_order_{order_id}"),
        types.InlineKeyboardButton("🗑 إلغاء الطلب", callback_data=f"delete_order_{order_id}")
    )
    return markup

def get_admin_group_keyboard(order_id):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("❌ إلغاء الطلب (للإدارة)", callback_data=f"admin_cancel_{order_id}"))
    return markup

def get_admin_vip_keyboard(user_id):
    markup = types.InlineKeyboardMarkup()
    markup.row(
        types.InlineKeyboardButton("✅ قبول الـ VIP", callback_data=f"admin_vip_accept_{user_id}"),
        types.InlineKeyboardButton("❌ رفض", callback_data=f"admin_vip_reject_{user_id}")
    )
    return markup

def get_admin_panel_keyboard():
    markup = types.InlineKeyboardMarkup()
    markup.row(types.InlineKeyboardButton("📊 إحصائيات عامة", callback_data="admin_stats"))
    markup.row(types.InlineKeyboardButton("⚙️ إدارة الأسابيع والتقارير", callback_data="admin_manage_weeks"))
    markup.row(types.InlineKeyboardButton("➕ إضافة أسبوع جديد", callback_data="admin_add_week"))
    markup.row(types.InlineKeyboardButton("📢 رسالة لكل الدفعة", callback_data="admin_broadcast"))
    return markup

def get_admin_weeks_report_keyboard(weeks):
    markup = types.InlineKeyboardMarkup()
    for w in weeks:
        status = "🟢" if w['is_open'] else "🔴"
        markup.add(types.InlineKeyboardButton(text=f"{status} {w['name']}", callback_data=f"admin_report_{w['id']}"))
    markup.add(types.InlineKeyboardButton("🔙 رجوع", callback_data="admin_back_panel"))
    return markup

def get_single_week_admin_keyboard(week_id, is_open):
    markup = types.InlineKeyboardMarkup()
    toggle_text = "🔒 إغلاق الحجز" if is_open else "🔓 فتح الحجز"
    markup.add(types.InlineKeyboardButton(toggle_text, callback_data=f"admin_toggle_{week_id}"))
    markup.add(types.InlineKeyboardButton("🔔 إرسال إشعار للمشتركين هنا", callback_data=f"admin_notifyweek_{week_id}"))
    markup.add(types.InlineKeyboardButton("🗑️ حذف الأسبوع", callback_data=f"admin_delweek_prompt_{week_id}"))
    markup.add(types.InlineKeyboardButton("🔙 رجوع للأسابيع", callback_data="admin_manage_weeks"))
    return markup

def get_add_week_options_keyboard():
    markup = types.InlineKeyboardMarkup()
    markup.row(
        types.InlineKeyboardButton("✅ نعم (مفعل)", callback_data="addweek_opt_1"),
        types.InlineKeyboardButton("❌ لا (بدون خيارات)", callback_data="addweek_opt_0")
    )
    return markup

def get_delete_week_confirm_keyboard(week_id):
    markup = types.InlineKeyboardMarkup()
    markup.row(
        types.InlineKeyboardButton("✅ نعم، احذف نهائياً", callback_data=f"admin_delweek_confirm_{week_id}"),
        types.InlineKeyboardButton("❌ تراجع", callback_data=f"admin_report_{week_id}")
    )
    return markup

# ==========================================
# دالة التقرير التفصيلي الجديدة (توزيع المحاضرات والسكاشن تلقائياً)
# ==========================================
def generate_week_report_text(week_id, week_name, is_open, has_options):
    query = """
        SELECT orders.lectures_count, orders.binding_type, orders.content_type, users.full_name, users.phone 
        FROM orders 
        JOIN users ON orders.user_id = users.telegram_id 
        WHERE orders.week_id = ?
    """
    orders = execute_query(query, (week_id,), fetchall=True)
    
    students_count = len(set([o['phone'] for o in orders])) if orders else 0
    
    status_text = "🟢 مفتوح للحجز" if is_open else "🔴 مغلق"
    opt_text = "مفعلة ✅" if has_options else "غير مفعلة ❌"
    
    msg = (
        f"📑 **تقرير: {week_name}**\n"
        f"الحالة: {status_text}\n"
        f"خيارات الطباعة: {opt_text}\n━━━━━━━━━━━━━━\n"
        f"👨‍🎓 عدد الطلاب اللي حجزوا: {students_count} طالب\n━━━━━━━━━━━━━━\n"
    )
    
    if has_options and orders:
        msg += f"📊 **كشف أعداد المطبعة النهائي:**\n\n"
        
        # 1. حساب المحاضرات (الطلبات اللي فيها 'محاضرات' + الطلبات اللي فيها 'محاضرات وسكاشن')
        lec_normal = sum(o['lectures_count'] for o in orders if o['content_type'] in ['محاضرات', 'محاضرات وسكاشن'] and o['binding_type'] == 'عادي')
        lec_spiral = sum(o['lectures_count'] for o in orders if o['content_type'] in ['محاضرات', 'محاضرات وسكاشن'] and o['binding_type'] == 'متكعب')
        
        msg += f"🔹 **إجمالي المحاضرات:**\n"
        msg += f"  - عادي: {lec_normal} نسخة\n"
        msg += f"  - متكعب: {lec_spiral} نسخة\n\n"
        
        # 2. حساب السكاشن (الطلبات اللي فيها 'سكاشن' + الطلبات اللي فيها 'محاضرات وسكاشن')
        sec_normal = sum(o['lectures_count'] for o in orders if o['content_type'] in ['سكاشن', 'محاضرات وسكاشن'] and o['binding_type'] == 'عادي')
        sec_spiral = sum(o['lectures_count'] for o in orders if o['content_type'] in ['سكاشن', 'محاضرات وسكاشن'] and o['binding_type'] == 'متكعب')
        
        msg += f"🔸 **إجمالي السكاشن:**\n"
        msg += f"  - عادي: {sec_normal} نسخة\n"
        msg += f"  - متكعب: {sec_spiral} نسخة\n━━━━━━━━━━━━━━\n"
            
    elif orders:
        c_lec = sum(o['lectures_count'] for o in orders if o['content_type'] in ['محاضرات', 'محاضرات وسكاشن'])
        c_sec = sum(o['lectures_count'] for o in orders if o['content_type'] in ['سكاشن', 'محاضرات وسكاشن'])
        
        msg += f"📊 **كشف أعداد المطبعة النهائي:**\n"
        msg += f"🔹 إجمالي المحاضرات: {c_lec} نسخة\n"
        msg += f"🔸 إجمالي السكاشن: {c_sec} نسخة\n━━━━━━━━━━━━━━\n"
        
    return msg

# ==========================================
# 5. أوامر التسجيل
# ==========================================
@bot.message_handler(commands=['start'])
def cmd_start(message):
    if message.chat.type != 'private': return
        
    user = execute_query("SELECT * FROM users WHERE telegram_id = ?", (message.from_user.id,), fetch=True)
    if user:
        bot.send_message(message.chat.id, f"مرحباً بك مجدداً يا {user['full_name']}!", reply_markup=get_main_menu_keyboard())
        USER_STATE[message.chat.id] = None
    else:
        bot.send_message(message.chat.id, "أهلاً بك في نظام الحجز.\n\nالرجاء إدخال اسمك الثلاثي:")
        USER_STATE[message.chat.id] = "waiting_for_name"

@bot.message_handler(func=lambda m: USER_STATE.get(m.chat.id) == "waiting_for_name" and m.chat.type == 'private')
def process_name(message):
    USER_DATA[message.chat.id] = {"full_name": message.text}
    bot.send_message(message.chat.id, "شكراً لك. الآن يرجى مشاركة رقم هاتفك عبر الزر بالأسفل:", reply_markup=get_contact_keyboard())
    USER_STATE[message.chat.id] = "waiting_for_phone"

@bot.message_handler(content_types=['contact'], func=lambda m: USER_STATE.get(m.chat.id) == "waiting_for_phone" and m.chat.type == 'private')
def process_phone(message):
    full_name = USER_DATA[message.chat.id]["full_name"]
    phone = message.contact.phone_number
    execute_query(
        "INSERT INTO users (telegram_id, username, full_name, phone) VALUES (?, ?, ?, ?)",
        (message.from_user.id, message.from_user.username, full_name, phone),
        commit=True
    )
    USER_STATE[message.chat.id] = None
    bot.send_message(message.chat.id, "✅ تم التسجيل بنجاح! يمكنك الآن استخدام البوت.", reply_markup=get_main_menu_keyboard())

# ==========================================
# 6. نظام الـ VIP (اشتراك الترم)
# ==========================================
@bot.message_handler(func=lambda m: m.text == "👑 اشتراك الترم الكامل" and m.chat.type == 'private')
def vip_subscription_start(message):
    user = execute_query("SELECT is_vip FROM users WHERE telegram_id = ?", (message.from_user.id,), fetch=True)
    if not user:
        bot.send_message(message.chat.id, "يرجى كتابة /start للتسجيل أولاً.")
        return
        
    if user['is_vip'] == 1:
        bot.send_message(message.chat.id, "👑 أنت مشترك في باقة الـ VIP بالفعل!\nيتم تسجيل طلباتك تلقائياً مع نزول كل أسبوع جديد.")
        return
    elif user['is_vip'] == 2:
        bot.send_message(message.chat.id, "⏳ طلب اشتراكك قيد المراجعة من قِبل الإدارة.")
        return

    bot.send_message(message.chat.id, "✨ **اشتراك الترم الكامل (VIP)**\nسيتم تسجيل طلبك تلقائياً في كل أسبوع جديد بنفس المواصفات التي ستختارها الآن.\n\nاختر المحتوى الافتراضي لك:", reply_markup=get_content_type_keyboard())
    USER_STATE[message.chat.id] = "waiting_for_vip_content"

# ==========================================
# 7. أوامر الحجز (Booking) - شامل العادي والـ VIP
# ==========================================
@bot.message_handler(func=lambda m: m.text == "📚 حجز جديد" and m.chat.type == 'private')
def new_booking(message):
    user = execute_query("SELECT * FROM users WHERE telegram_id = ?", (message.from_user.id,), fetch=True)
    if not user:
        bot.send_message(message.chat.id, "يرجى كتابة /start للتسجيل أولاً.")
        return

    weeks = execute_query("SELECT * FROM weeks", fetchall=True)
    if not weeks:
        bot.send_message(message.chat.id, "لا توجد أسابيع مسجلة حالياً.")
        return
    bot.send_message(message.chat.id, "اختر الأسبوع الذي تريد حجزه:", reply_markup=get_weeks_keyboard(weeks))

@bot.callback_query_handler(func=lambda call: call.data.startswith("week_"))
def process_week_selection(call):
    week_id = int(call.data.split("_")[1])
    week = execute_query("SELECT * FROM weeks WHERE id = ?", (week_id,), fetch=True)
    
    if not week['is_open']:
        bot.answer_callback_query(call.id, f"⚠️ عذراً، تم غلق حجز {week['name']}.", show_alert=True)
        return

    existing = execute_query("SELECT * FROM orders WHERE user_id = ? AND week_id = ?", (call.from_user.id, week_id), fetch=True)
    if existing:
        bot.answer_callback_query(call.id, "⚠️ لديك طلب بالفعل لهذا الأسبوع.", show_alert=True)
        return
    
    if call.message.chat.id not in USER_DATA: USER_DATA[call.message.chat.id] = {}
    USER_DATA[call.message.chat.id].update({
        "week_id": week['id'], 
        "week_name": week['name'],
        "has_options": week['has_options']
    })
    
    bot.edit_message_text(f"لقد اخترت: {week['name']}\n\nاختر المحتوى الذي تريده:", call.message.chat.id, call.message.message_id, reply_markup=get_content_type_keyboard())
    USER_STATE[call.message.chat.id] = "waiting_for_content_type"

@bot.callback_query_handler(func=lambda call: call.data.startswith("content_") and USER_STATE.get(call.message.chat.id) in ["waiting_for_content_type", "waiting_for_vip_content"])
def process_content_selection(call):
    content_type = call.data.split("_")[1]
    USER_DATA[call.message.chat.id]["content_type"] = content_type
    
    bot.edit_message_text(f"المحتوى: {content_type}\n\nكم عدد النسخ التي تريد حجزها؟ (اكتب رقماً صحيحاً)", call.message.chat.id, call.message.message_id)
    
    if USER_STATE[call.message.chat.id] == "waiting_for_content_type":
        USER_STATE[call.message.chat.id] = "waiting_for_lectures_count"
    else:
        USER_STATE[call.message.chat.id] = "waiting_for_vip_count"

@bot.message_handler(func=lambda m: USER_STATE.get(m.chat.id) in ["waiting_for_lectures_count", "waiting_for_vip_count"] and m.chat.type == 'private')
def process_lectures_count(message):
    if not message.text.isdigit() or int(message.text) <= 0:
        bot.send_message(message.chat.id, "يرجى إدخال رقم صحيح أكبر من الصفر.")
        return
    
    count = int(message.text)
    USER_DATA[message.chat.id]["lectures_count"] = count
    
    is_vip_flow = (USER_STATE[message.chat.id] == "waiting_for_vip_count")
    has_opt = USER_DATA[message.chat.id].get("has_options", 1) if not is_vip_flow else 1
    
    if has_opt:
        bot.send_message(message.chat.id, "اختر نوع الطباعة والتجليد:", reply_markup=get_binding_type_keyboard())
        USER_STATE[message.chat.id] = "waiting_for_vip_binding" if is_vip_flow else "waiting_for_binding_type"
    else:
        USER_DATA[message.chat.id]["binding_type"] = None
        show_booking_summary(message.chat.id, is_vip_flow)

@bot.callback_query_handler(func=lambda call: call.data.startswith("bind_") and USER_STATE.get(call.message.chat.id) in ["waiting_for_binding_type", "waiting_for_vip_binding"])
def process_binding_type(call):
    binding_type = call.data.split("_")[1]
    USER_DATA[call.message.chat.id]["binding_type"] = binding_type
    is_vip_flow = (USER_STATE[call.message.chat.id] == "waiting_for_vip_binding")
    
    bot.delete_message(call.message.chat.id, call.message.message_id)
    show_booking_summary(call.message.chat.id, is_vip_flow)

def show_booking_summary(chat_id, is_vip_flow=False):
    data = USER_DATA[chat_id]
    
    if is_vip_flow:
        summary = "👑 **ملخص اشتراك الـ VIP**\n"
    else:
        summary = f"---------------------\nالأسبوع: {data['week_name']}\n"
        
    summary += f"المحتوى: {data['content_type']}\nعدد النسخ: {data['lectures_count']}"
    
    if data.get('binding_type'): summary += f"\nنوع الطباعة: {data['binding_type']}"
    summary += "\n---------------------"
    
    bot.send_message(chat_id, summary, reply_markup=get_confirmation_keyboard(vip=is_vip_flow))
    USER_STATE[chat_id] = "waiting_for_vip_confirmation" if is_vip_flow else "waiting_for_confirmation"

# تأكيد الحجز العادي
@bot.callback_query_handler(func=lambda call: call.data in ["confirm_yes", "confirm_no"] and USER_STATE.get(call.message.chat.id) == "waiting_for_confirmation")
def process_confirmation(call):
    if call.data == "confirm_no":
        bot.edit_message_text("❌ تم إلغاء الحجز.", call.message.chat.id, call.message.message_id)
        USER_STATE[call.message.chat.id] = None
        return

    data = USER_DATA[call.message.chat.id]
    week = execute_query("SELECT is_open FROM weeks WHERE id = ?", (data['week_id'],), fetch=True)
    if not week['is_open']:
        bot.edit_message_text(f"⚠️ عذراً، تم غلق حجز {data['week_name']} منذ لحظات.", call.message.chat.id, call.message.message_id)
        USER_STATE[call.message.chat.id] = None
        return

    user = execute_query("SELECT * FROM users WHERE telegram_id = ?", (call.from_user.id,), fetch=True)
    
    b_type = data.get('binding_type')
    
    order_id = execute_query(
        "INSERT INTO orders (user_id, week_id, content_type, lectures_count, binding_type, notes) VALUES (?, ?, ?, ?, ?, ?)",
        (user['telegram_id'], data['week_id'], data['content_type'], data['lectures_count'], b_type, None),
        commit=True
    )
    order_number = f"#{order_id + 1000}"
    
    user_msg = f"✅ تم تأكيد حجزك بنجاح.\n\nرقم الطلب: {order_number}\nالأسبوع: {data['week_name']}\nالمحتوى: {data['content_type']}\nعدد النسخ: {data['lectures_count']}"
    if b_type: user_msg += f"\nالنوع: {b_type}"
    bot.edit_message_text(user_msg, call.message.chat.id, call.message.message_id)
    
    date_now = datetime.now().strftime('%Y-%m-%d %H:%M')
    admin_msg = (
        f"📥 طلب حجز مؤكد\n━━━━━━━━━━━━━━\n"
        f"👤 الاسم: {user['full_name']}\n📱 الهاتف: {user['phone']}\n🆔 Telegram ID: {user['telegram_id']}\n"
        f"📦 رقم الطلب: {order_number}\n📚 الأسبوع: {data['week_name']}\n📑 المحتوى: {data['content_type']}\n📄 عدد النسخ: {data['lectures_count']}\n"
    )
    if b_type: admin_msg += f"🖨️ نوع الطباعة: {b_type}\n"
    admin_msg += f"📅 الوقت: {date_now}\n━━━━━━━━━━━━━━"
    
    sent_msg = bot.send_message(ADMIN_GROUP_ID, admin_msg, reply_markup=get_admin_group_keyboard(order_id))
    execute_query("UPDATE orders SET admin_message_id = ? WHERE id = ?", (sent_msg.message_id, order_id), commit=True)
    USER_STATE[call.message.chat.id] = None

# تأكيد الـ VIP
@bot.callback_query_handler(func=lambda call: call.data in ["vipconfirm_yes", "vipconfirm_no"] and USER_STATE.get(call.message.chat.id) == "waiting_for_vip_confirmation")
def process_vip_confirmation(call):
    if call.data == "vipconfirm_no":
        bot.edit_message_text("❌ تم إلغاء طلب الاشتراك.", call.message.chat.id, call.message.message_id)
        USER_STATE[call.message.chat.id] = None
        return

    data = USER_DATA[call.message.chat.id]
    user_id = call.from_user.id
    user = execute_query("SELECT full_name, phone FROM users WHERE telegram_id = ?", (user_id,), fetch=True)
    
    execute_query(
        "UPDATE users SET is_vip = 2, vip_content_type = ?, vip_lectures_count = ?, vip_binding_type = ? WHERE telegram_id = ?",
        (data['content_type'], data['lectures_count'], data.get('binding_type'), user_id),
        commit=True
    )
    
    bot.edit_message_text("⏳ تم إرسال طلب اشتراكك في الـ VIP للإدارة للمراجعة.", call.message.chat.id, call.message.message_id)
    
    admin_msg = (
        f"👑 **طلب اشتراك VIP جديد**\n━━━━━━━━━━━━━━\n"
        f"👤 الاسم: {user['full_name']}\n📱 الهاتف: {user['phone']}\n"
        f"📑 المحتوى: {data['content_type']}\n📄 النسخ: {data['lectures_count']}\n"
    )
    if data.get('binding_type'): admin_msg += f"🖨️ الطباعة: {data['binding_type']}\n"
    
    bot.send_message(ADMIN_GROUP_ID, admin_msg, reply_markup=get_admin_vip_keyboard(user_id))
    USER_STATE[call.message.chat.id] = None

# ==========================================
# 8. أوامر جروب الإدارة (VIP وإلغاء الطلبات)
# ==========================================
@bot.callback_query_handler(func=lambda call: call.data.startswith("admin_vip_accept_"))
def accept_vip_request(call):
    if call.from_user.id not in ADMIN_IDS: return
    user_id = int(call.data.split("_")[3])
    execute_query("UPDATE users SET is_vip = 1 WHERE telegram_id = ?", (user_id,), commit=True)
    bot.edit_message_text(call.message.text + "\n\n✅ تم القبول والتفعيل.", call.message.chat.id, call.message.message_id)
    try: bot.send_message(user_id, "👑 **مرحباً بك في باقة الـ VIP!**\nتم تفعيل اشتراكك بنجاح، سيتم تسجيل طلباتك القادمة أوتوماتيكياً مع كل أسبوع جديد.")
    except: pass

@bot.callback_query_handler(func=lambda call: call.data.startswith("admin_vip_reject_"))
def reject_vip_request(call):
    if call.from_user.id not in ADMIN_IDS: return
    user_id = int(call.data.split("_")[3])
    execute_query("UPDATE users SET is_vip = 0 WHERE telegram_id = ?", (user_id,), commit=True)
    bot.edit_message_text(call.message.text + "\n\n❌ تم الرفض.", call.message.chat.id, call.message.message_id)
    try: bot.send_message(user_id, "❌ عذراً، تم رفض طلب اشتراكك في الـ VIP من قِبل الإدارة.")
    except: pass

@bot.callback_query_handler(func=lambda call: call.data.startswith("admin_cancel_"))
def admin_cancel_order(call):
    if call.from_user.id not in ADMIN_IDS:
        bot.answer_callback_query(call.id, "ليس لديك صلاحية.", show_alert=True)
        return
    order_id = int(call.data.split("_")[2])
    order = execute_query("SELECT orders.*, weeks.name as week_name FROM orders JOIN weeks ON orders.week_id = weeks.id WHERE orders.id = ?", (order_id,), fetch=True)
    if not order:
        bot.answer_callback_query(call.id, "الطلب غير موجود أو تم حذفه مسبقاً.", show_alert=True)
        return
    execute_query("DELETE FROM orders WHERE id = ?", (order_id,), commit=True)
    new_text = call.message.text + "\n\n❌ تم إلغاء الطلب من قِبل الإدارة."
    bot.edit_message_text(new_text, call.message.chat.id, call.message.message_id)
    try: bot.send_message(order['user_id'], f"⚠️ عذراً، تم إلغاء طلبك رقم #{order['id'] + 1000} للأسبوع: {order['week_name']} من قِبل الإدارة.")
    except: pass

# ==========================================
# 9. أوامر طلباتي (My Orders)
# ==========================================
@bot.message_handler(func=lambda m: m.text == "📋 طلباتي" and m.chat.type == 'private')
def my_orders_list(message):
    query = "SELECT orders.*, weeks.name as week_name FROM orders JOIN weeks ON orders.week_id = weeks.id WHERE user_id = ?"
    orders = execute_query(query, (message.from_user.id,), fetchall=True)
    if not orders:
        bot.send_message(message.chat.id, "ليس لديك أي طلبات حالياً.")
        return
    bot.send_message(message.chat.id, "اختر الطلب للتفاصيل:", reply_markup=get_my_orders_keyboard(orders))

@bot.callback_query_handler(func=lambda call: call.data.startswith("view_order_"))
def view_order(call):
    order_id = int(call.data.split("_")[2])
    order = execute_query("SELECT orders.*, weeks.name as week_name FROM orders JOIN weeks ON orders.week_id = weeks.id WHERE orders.id = ?", (order_id,), fetch=True)
    if not order:
        bot.answer_callback_query(call.id, "عذراً، هذا الطلب غير موجود.", show_alert=True)
        return
    msg = f"📦 رقم الطلب: #{order['id'] + 1000}\n📚 الأسبوع: {order['week_name']}\n📑 المحتوى: {order['content_type']}\n📄 عدد النسخ: {order['lectures_count']}"
    if order['binding_type']: msg += f"\n🖨️ النوع: {order['binding_type']}"
    bot.edit_message_text(msg, call.message.chat.id, call.message.message_id, reply_markup=get_order_actions_keyboard(order['id']))

@bot.callback_query_handler(func=lambda call: call.data.startswith("delete_order_"))
def delete_order_prompt(call):
    order_id = int(call.data.split("_")[2])
    order = execute_query("SELECT orders.*, weeks.is_open FROM orders JOIN weeks ON orders.week_id = weeks.id WHERE orders.id = ?", (order_id,), fetch=True)
    if not order['is_open']:
        bot.answer_callback_query(call.id, "⚠️ لا يمكنك الإلغاء لأن الإدارة أغلقت الأسبوع.", show_alert=True)
        return
    USER_DATA[call.message.chat.id] = {"delete_order_id": order_id}
    bot.edit_message_text("هل أنت متأكد من إلغاء هذا الطلب بشكل نهائي؟", call.message.chat.id, call.message.message_id, reply_markup=get_confirmation_keyboard())
    USER_STATE[call.message.chat.id] = "waiting_for_delete_confirmation"

@bot.callback_query_handler(func=lambda call: call.data in ["confirm_yes", "confirm_no"] and USER_STATE.get(call.message.chat.id) == "waiting_for_delete_confirmation")
def process_delete_confirm(call):
    if call.data == "confirm_no":
        bot.edit_message_text("❌ تم التراجع عن الإلغاء.", call.message.chat.id, call.message.message_id)
        USER_STATE[call.message.chat.id] = None
        return
    order_id = USER_DATA[call.message.chat.id]["delete_order_id"]
    order = execute_query("SELECT orders.*, weeks.is_open, weeks.name as week_name, users.full_name FROM orders JOIN weeks ON orders.week_id = weeks.id JOIN users ON orders.user_id = users.telegram_id WHERE orders.id = ?", (order_id,), fetch=True)
    if not order['is_open']:
        bot.edit_message_text("⚠️ تم إغلاق الأسبوع للتو. لا يمكنك الإلغاء.", call.message.chat.id, call.message.message_id)
        return
    execute_query("DELETE FROM orders WHERE id = ?", (order_id,), commit=True)
    bot.edit_message_text("❌ تم إلغاء الطلب بنجاح.", call.message.chat.id, call.message.message_id)
    try:
        bot.delete_message(ADMIN_GROUP_ID, order['admin_message_id'])
        bot.send_message(ADMIN_GROUP_ID, f"❌ الطالب {order['full_name']} قام بإلغاء طلبه رقم #{order['id'] + 1000} للأسبوع: {order['week_name']}.")
    except: pass
    USER_STATE[call.message.chat.id] = None

@bot.callback_query_handler(func=lambda call: call.data.startswith("edit_order_"))
def edit_order_prompt(call):
    order_id = int(call.data.split("_")[2])
    order = execute_query("SELECT orders.*, weeks.is_open FROM orders JOIN weeks ON orders.week_id = weeks.id WHERE orders.id = ?", (order_id,), fetch=True)
    if not order['is_open']:
        bot.answer_callback_query(call.id, "⚠️ لا يمكنك التعديل لأن الإدارة أغلقت الأسبوع.", show_alert=True)
        return
    USER_DATA[call.message.chat.id] = {"edit_order_id": order_id}
    bot.edit_message_text("أدخل عدد النسخ الجديد:", call.message.chat.id, call.message.message_id)
    USER_STATE[call.message.chat.id] = "waiting_for_edit_lectures"

@bot.message_handler(func=lambda m: USER_STATE.get(m.chat.id) == "waiting_for_edit_lectures" and m.chat.type == 'private')
def edit_order_count(message):
    if not message.text.isdigit() or int(message.text) <= 0:
        bot.send_message(message.chat.id, "يرجى إدخال رقم صحيح.")
        return
    USER_DATA[message.chat.id]["new_count"] = int(message.text)
    bot.send_message(message.chat.id, f"العدد الجديد: {message.text}\nهل تريد حفظ التعديل؟", reply_markup=get_confirmation_keyboard())
    USER_STATE[message.chat.id] = "waiting_for_edit_confirmation"

@bot.callback_query_handler(func=lambda call: call.data in ["confirm_yes", "confirm_no"] and USER_STATE.get(call.message.chat.id) == "waiting_for_edit_confirmation")
def save_order_edit(call):
    if call.data == "confirm_no":
        bot.edit_message_text("❌ تم التراجع عن التعديل.", call.message.chat.id, call.message.message_id)
        USER_STATE[call.message.chat.id] = None
        return
    data = USER_DATA[call.message.chat.id]
    order = execute_query("SELECT orders.*, weeks.is_open, weeks.name as week_name, users.full_name, users.phone, users.telegram_id FROM orders JOIN weeks ON orders.week_id = weeks.id JOIN users ON orders.user_id = users.telegram_id WHERE orders.id = ?", (data['edit_order_id'],), fetch=True)
    if not order['is_open']: return
    execute_query("UPDATE orders SET lectures_count = ? WHERE id = ?", (data['new_count'], order['id']), commit=True)
    admin_msg = f"✏️ طلب معدل\n━━━━━━━━━━━━━━\n👤 الاسم: {order['full_name']}\n📱 الهاتف: {order['phone']}\n📦 الطلب: #{order['id'] + 1000}\n📚 الأسبوع: {order['week_name']}\n📑 المحتوى: {order['content_type']}\n📄 النسخ: {data['new_count']}\n"
    if order['binding_type']: admin_msg += f"🖨️ نوع الطباعة: {order['binding_type']}\n"
    admin_msg += "\n⚠️ هذا الطلب تم تعديله بواسطة الطالب.\n━━━━━━━━━━━━━━"
    try: bot.delete_message(ADMIN_GROUP_ID, order['admin_message_id'])
    except: pass
    sent_msg = bot.send_message(ADMIN_GROUP_ID, admin_msg, reply_markup=get_admin_group_keyboard(order['id']))
    execute_query("UPDATE orders SET admin_message_id = ? WHERE id = ?", (sent_msg.message_id, order['id']), commit=True)
    bot.edit_message_text("✅ تم تعديل طلبك بنجاح.", call.message.chat.id, call.message.message_id)
    USER_STATE[call.message.chat.id] = None

# ==========================================
# 10. لوحة تحكم الإدارة + إنشاء الأسابيع وتسجيل الـ VIP تلقائياً
# ==========================================
@bot.message_handler(commands=['admin'])
def admin_dashboard(message):
    if message.from_user.id not in ADMIN_IDS: return
    bot.send_message(message.chat.id, "🛠 **مرحباً بك في لوحة تحكم الإدارة**\n\nاختر من القائمة بالأسفل:", reply_markup=get_admin_panel_keyboard())

@bot.callback_query_handler(func=lambda call: call.data == "admin_back_panel")
def admin_back_panel(call):
    if call.from_user.id not in ADMIN_IDS: return
    bot.edit_message_text("🛠 **مرحباً بك في لوحة تحكم الإدارة**\n\nاختر من القائمة بالأسفل:", call.message.chat.id, call.message.message_id, reply_markup=get_admin_panel_keyboard())

@bot.callback_query_handler(func=lambda call: call.data == "admin_stats")
def show_general_stats(call):
    if call.from_user.id not in ADMIN_IDS: return
    total_users = execute_query("SELECT COUNT(*) FROM users", fetch=True)[0]
    vip_users = execute_query("SELECT COUNT(*) FROM users WHERE is_vip = 1", fetch=True)[0]
    total_orders = execute_query("SELECT COUNT(*) FROM orders", fetch=True)[0]
    bot.edit_message_text(f"📊 **الإحصائيات العامة**\n\n👨‍🎓 إجمالي الطلاب: {total_users}\n👑 طلاب الـ VIP (اشتراك ترم): {vip_users}\n📦 إجمالي الطلبات النشطة: {total_orders}", call.message.chat.id, call.message.message_id, reply_markup=get_admin_panel_keyboard())

@bot.callback_query_handler(func=lambda call: call.data == "admin_manage_weeks")
def show_weeks_report_menu(call):
    if call.from_user.id not in ADMIN_IDS: return
    weeks = execute_query("SELECT * FROM weeks", fetchall=True)
    if not weeks:
        bot.answer_callback_query(call.id, "لا توجد أسابيع مسجلة حالياً.", show_alert=True)
        return
    bot.edit_message_text("⚙️ **إدارة الأسابيع:**\nاختر الأسبوع לעرض التفاصيل أو الإشعارات:", call.message.chat.id, call.message.message_id, reply_markup=get_admin_weeks_report_keyboard(weeks))

@bot.callback_query_handler(func=lambda call: call.data.startswith("admin_report_"))
def show_specific_week_report(call):
    if call.from_user.id not in ADMIN_IDS: return
    week_id = int(call.data.split("_")[2])
    week = execute_query("SELECT * FROM weeks WHERE id = ?", (week_id,), fetch=True)
    msg = generate_week_report_text(week_id, week['name'], week['is_open'], week['has_options'])
    bot.edit_message_text(msg, call.message.chat.id, call.message.message_id, reply_markup=get_single_week_admin_keyboard(week_id, week['is_open']))

@bot.callback_query_handler(func=lambda call: call.data.startswith("admin_toggle_"))
def toggle_week_status(call):
    if call.from_user.id not in ADMIN_IDS: return
    week_id = int(call.data.split("_")[2])
    week = execute_query("SELECT * FROM weeks WHERE id = ?", (week_id,), fetch=True)
    new_status = 0 if week['is_open'] else 1
    execute_query("UPDATE weeks SET is_open = ? WHERE id = ?", (new_status, week_id), commit=True)
    bot.answer_callback_query(call.id, "تم التحديث.")
    if new_status == 0:
        report_msg = generate_week_report_text(week_id, week['name'], new_status, week['has_options'])
        try: bot.send_message(ADMIN_GROUP_ID, f"🔒 **تم إغلاق الأسبوع!**\nإليك التقرير النهائي:\n\n{report_msg}")
        except: pass
    show_specific_week_report(call)

@bot.callback_query_handler(func=lambda call: call.data == "admin_add_week")
def admin_add_week_prompt(call):
    if call.from_user.id not in ADMIN_IDS: return
    msg = bot.edit_message_text("➕ **إضافة أسبوع جديد**\nالرجاء كتابة اسم الأسبوع الآن:", call.message.chat.id, call.message.message_id)
    bot.register_next_step_handler(msg, process_add_week_name)

def process_add_week_name(message):
    week_name = message.text.strip()
    if message.chat.id not in USER_DATA: USER_DATA[message.chat.id] = {}
    USER_DATA[message.chat.id]["new_week_name"] = week_name
    bot.send_message(message.chat.id, f"الاسم: {week_name}\n\nهل تريد تفعيل خيارات الطباعة (عادي/متكعب)؟", reply_markup=get_add_week_options_keyboard())

@bot.callback_query_handler(func=lambda call: call.data.startswith("addweek_opt_"))
def process_add_week_save(call):
    if call.from_user.id not in ADMIN_IDS: return
    has_options = int(call.data.split("_")[2])
    week_name = USER_DATA.get(call.message.chat.id, {}).get("new_week_name")
    
    try:
        execute_query("INSERT INTO weeks (name, has_options) VALUES (?, ?)", (week_name, has_options), commit=True)
        week = execute_query("SELECT id FROM weeks WHERE name = ?", (week_name,), fetch=True)
        week_id = week['id']
        
        # تسجيل طلبات الـ VIP أوتوماتيكياً
        vips = execute_query("SELECT * FROM users WHERE is_vip = 1", fetchall=True)
        vip_count = 0
        for v in vips:
            b_type = v['vip_binding_type'] if has_options else None
            execute_query(
                "INSERT INTO orders (user_id, week_id, content_type, lectures_count, binding_type, notes) VALUES (?, ?, ?, ?, ?, ?)",
                (v['telegram_id'], week_id, v['vip_content_type'], v['vip_lectures_count'], b_type, None), commit=True
            )
            vip_count += 1
            try:
                bot.send_message(v['telegram_id'], f"👑 **إشعار VIP**\nتم نزول {week_name} وتم تسجيل طلبك تلقائياً كالمعتاد.")
            except: pass
            
        bot.edit_message_text(f"✅ تم إضافة **{week_name}** بنجاح.\nتم تسجيل الطلب تلقائياً لعدد {vip_count} طالب VIP.", call.message.chat.id, call.message.message_id, reply_markup=get_admin_panel_keyboard())
    except sqlite3.IntegrityError:
        bot.edit_message_text("⚠️ عذراً، هذا الأسبوع موجود بالفعل.", call.message.chat.id, call.message.message_id, reply_markup=get_admin_panel_keyboard())

# ==========================================
# 11. الإشعارات المخصصة والعامة
# ==========================================
@bot.callback_query_handler(func=lambda call: call.data.startswith("admin_notifyweek_"))
def notify_specific_week(call):
    if call.from_user.id not in ADMIN_IDS: return
    week_id = int(call.data.split("_")[2])
    msg = bot.edit_message_text("🔔 **إشعار مخصص للمشتركين**\n\nأرسل الرسالة الآن وسيتم إرسالها فقط للطلاب الذين حجزوا في هذا الأسبوع:", call.message.chat.id, call.message.message_id)
    if call.message.chat.id not in USER_DATA: USER_DATA[call.message.chat.id] = {}
    USER_DATA[call.message.chat.id]['notify_week_id'] = week_id
    bot.register_next_step_handler(msg, process_notify_week)

def process_notify_week(message):
    week_id = USER_DATA.get(message.chat.id, {}).get('notify_week_id')
    users = execute_query("SELECT DISTINCT user_id FROM orders WHERE week_id = ?", (week_id,), fetchall=True)
    if not users:
        bot.send_message(message.chat.id, "لا يوجد طلاب في هذا الأسبوع.", reply_markup=get_admin_panel_keyboard())
        return
    bot.send_message(message.chat.id, "⏳ جاري الإرسال...")
    sent, failed = 0, 0
    for u in users:
        try: bot.copy_message(u['user_id'], message.chat.id, message.message_id); sent += 1; time.sleep(0.05)
        except: failed += 1
    bot.send_message(message.chat.id, f"✅ تم الإرسال لمشتركي الأسبوع!\nنجح: {sent} | فشل: {failed}", reply_markup=get_admin_panel_keyboard())

@bot.callback_query_handler(func=lambda call: call.data == "admin_broadcast")
def admin_broadcast_prompt(call):
    if call.from_user.id not in ADMIN_IDS: return
    msg = bot.edit_message_text("📢 **إرسال رسالة لكل الدفعة**\nأرسل رسالتك الآن لتصل لجميع المشتركين في البوت:", call.message.chat.id, call.message.message_id)
    bot.register_next_step_handler(msg, process_broadcast)

def process_broadcast(message):
    users = execute_query("SELECT telegram_id FROM users", fetchall=True)
    bot.send_message(message.chat.id, "⏳ جاري الإرسال...")
    sent, failed = 0, 0
    for u in users:
        try: bot.copy_message(u['telegram_id'], message.chat.id, message.message_id); sent += 1; time.sleep(0.05)
        except: failed += 1
    bot.send_message(message.chat.id, f"✅ تم الإرسال للدفعة!\nنجح: {sent} | فشل: {failed}", reply_markup=get_admin_panel_keyboard())

# ==========================================
# 12. حذف الأسابيع والأزرار الثابتة
# ==========================================
@bot.callback_query_handler(func=lambda call: call.data.startswith("admin_delweek_prompt_"))
def prompt_delete_week(call):
    if call.from_user.id not in ADMIN_IDS: return
    week_id = int(call.data.split("_")[3])
    bot.edit_message_text("⚠️ **تحذير!**\nهل أنت متأكد من حذف هذا الأسبوع بجميع طلباته؟", call.message.chat.id, call.message.message_id, reply_markup=get_delete_week_confirm_keyboard(week_id))

@bot.callback_query_handler(func=lambda call: call.data.startswith("admin_delweek_confirm_"))
def confirm_delete_week(call):
    if call.from_user.id not in ADMIN_IDS: return
    week_id = int(call.data.split("_")[3])
    execute_query("DELETE FROM orders WHERE week_id = ?", (week_id,), commit=True)
    execute_query("DELETE FROM weeks WHERE id = ?", (week_id,), commit=True)
    bot.answer_callback_query(call.id, "تم الحذف بنجاح.")
    show_weeks_report_menu(call)

@bot.message_handler(func=lambda m: m.text == "📞 التواصل مع الإدارة" and m.chat.type == 'private')
def static_buttons(message):
    bot.send_message(message.chat.id, "للتواصل مع الدعم الفني: @AbdullahAdmin")

# تشغيل البوت
if __name__ == "__main__":
    print("Bot is running...")
    bot.infinity_polling(skip_pending=True)
