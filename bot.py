#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Instagram Bot - بوت التيليجرام للتحكم في Instagram
يمكن إدخال بيانات Instagram عبر البوت
"""

import os
import logging
import asyncio
from datetime import datetime
from dotenv import load_dotenv

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes, MessageHandler, filters, ConversationHandler

from instagram_bot import InstagramBot

load_dotenv()

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# متغيرات البوت
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
ALLOWED_USERS = [int(id.strip()) for id in os.getenv("ALLOWED_USERS", "").split(",") if id.strip()]

# حالات المحادثة
(WAITING_USERNAME, WAITING_PASSWORD, WAITING_CODE, WAITING_FOLLOW_TARGET) = range(4)

# متغيرات البوت
instagram_bot = None
current_user_data = {}

def is_authorized(update: Update) -> bool:
    user_id = update.effective_user.id
    return user_id in ALLOWED_USERS

async def send_message_to_user(update: Update, text: str):
    """إرسال رسالة للمستخدم"""
    try:
        await update.message.reply_text(text)
    except:
        pass

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """بدء البوت"""
    if not is_authorized(update):
        await update.message.reply_text("⛔ غير مصرح لك باستخدام هذا البوت")
        return
    
    keyboard = []
    
    if instagram_bot and instagram_bot.is_logged_in:
        keyboard = [
            [InlineKeyboardButton("📊 الإحصائيات", callback_data="stats")],
            [InlineKeyboardButton("👥 الحسابات التي لا تتابعك", callback_data="non_followers")],
            [InlineKeyboardButton("❌ إلغاء متابعة الكل", callback_data="unfollow_all")],
            [InlineKeyboardButton("➕ إضافة متابعين (50)", callback_data="add_50")],
            [InlineKeyboardButton("🔥 رشق متابعين (100)", callback_data="mass_100")],
            [InlineKeyboardButton("👤 متابعة من حساب", callback_data="follow_from")],
            [InlineKeyboardButton("ℹ️ حالة البوت", callback_data="status")],
            [InlineKeyboardButton("🚪 تسجيل الخروج", callback_data="logout")]
        ]
    else:
        keyboard = [
            [InlineKeyboardButton("🔐 تسجيل الدخول", callback_data="login")],
            [InlineKeyboardButton("ℹ️ المساعدة", callback_data="help")]
        ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    status = "✅ مسجل" if instagram_bot and instagram_bot.is_logged_in else "❌ غير مسجل"
    username = instagram_bot.username if instagram_bot and instagram_bot.username else "غير محدد"
    
    await update.message.reply_text(
        f"🤖 <b>بوت Instagram</b>\n\n"
        f"📱 الحساب: @{username}\n"
        f"🔐 الحالة: {status}\n\n"
        f"اختر أحد الخيارات:",
        reply_markup=reply_markup,
        parse_mode='HTML'
    )

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """معالجة أزرار القائمة"""
    query = update.callback_query
    await query.answer()
    
    if not is_authorized(update):
        await query.edit_message_text("⛔ غير مصرح لك")
        return
    
    data = query.data
    
    if data == "login":
        await query.edit_message_text("📱 <b>تسجيل الدخول إلى Instagram</b>\n\nأرسل اسم المستخدم:", parse_mode='HTML')
        return WAITING_USERNAME
    
    elif data == "stats":
        await show_stats(query)
    
    elif data == "non_followers":
        await show_non_followers(query)
    
    elif data == "unfollow_all":
        await unfollow_non_followers(query)
    
    elif data == "add_50":
        await add_followers(query, 50)
    
    elif data == "mass_100":
        await mass_follow(query, 100)
    
    elif data == "follow_from":
        await query.edit_message_text("📱 أرسل اسم الحساب الذي تريد متابعة متابعيه (بدون @):")
        return WAITING_FOLLOW_TARGET
    
    elif data == "status":
        await show_status(query)
    
    elif data == "logout":
        await logout_bot(query)
    
    elif data == "help":
        await show_help(query)
    
    return ConversationHandler.END

async def show_stats(query):
    """عرض الإحصائيات"""
    if not instagram_bot or not instagram_bot.is_logged_in:
        await query.edit_message_text("❌ البوت غير مسجل الدخول. استخدم تسجيل الدخول أولاً")
        return
    
    stats = instagram_bot.get_stats()
    if "error" in stats:
        await query.edit_message_text(f"❌ خطأ: {stats['error']}")
        return
    
    message = (
        f"📊 <b>إحصائيات الحساب</b>\n\n"
        f"👤 المستخدم: @{stats['username']}\n"
        f"👥 المتابعين: {stats['followers']:,}\n"
        f"👤 الذين تتابعهم: {stats['following']:,}\n"
        f"❌ لا يتابعونك: {stats['non_followers']:,}\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"✅ تمت متابعة اليوم: {stats['followed_today']}/{stats['max_follow']}\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"🕐 آخر تحديث: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )
    
    keyboard = [[InlineKeyboardButton("🔄 تحديث", callback_data="stats")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(message, parse_mode='HTML', reply_markup=reply_markup)

async def show_non_followers(query):
    """عرض الحسابات التي لا تتابعك"""
    if not instagram_bot or not instagram_bot.is_logged_in:
        await query.edit_message_text("❌ البوت غير مسجل الدخول")
        return
    
    await query.edit_message_text("⏳ جاري تحميل القوائم...")
    
    stats = instagram_bot.get_stats()
    if "error" in stats:
        await query.edit_message_text(f"❌ {stats['error']}")
        return
    
    if stats['non_followers'] == 0:
        await query.edit_message_text("✅ جميع الحسابات التي تتابعها تتابعك!")
        return
    
    non_followers_list = stats['non_followers_list'][:20]
    message = f"❌ <b>الحسابات التي لا تتابعك ({stats['non_followers']})</b>\n\n"
    
    for i, username in enumerate(non_followers_list, 1):
        message += f"{i}. @{username}\n"
    
    if stats['non_followers'] > 20:
        message += f"\n... و {stats['non_followers'] - 20} حساب آخر"
    
    keyboard = [[InlineKeyboardButton("❌ إلغاء متابعة الكل", callback_data="unfollow_all")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(message, parse_mode='HTML', reply_markup=reply_markup)

async def unfollow_non_followers(query):
    """إلغاء متابعة الحسابات التي لا تتابعك"""
    if not instagram_bot or not instagram_bot.is_logged_in:
        await query.edit_message_text("❌ البوت غير مسجل الدخول")
        return
    
    await query.edit_message_text("⏳ جاري إلغاء المتابعة... قد يستغرق هذا وقتاً")
    
    result = instagram_bot.unfollow_non_followers()
    
    if "error" in result:
        await query.edit_message_text(f"❌ {result['error']}")
    else:
        message = f"✅ <b>نتيجة إلغاء المتابعة</b>\n\n"
        message += f"✓ تم إلغاء متابعة: {result.get('unfollowed', 0)}\n"
        message += f"✗ فشل: {result.get('failed', 0)}\n"
        message += f"📊 إجمالي المستهدفين: {result.get('total', 0)}"
        await query.edit_message_text(message, parse_mode='HTML')

async def add_followers(query, count: int):
    """إضافة متابعين"""
    if not instagram_bot or not instagram_bot.is_logged_in:
        await query.edit_message_text("❌ البوت غير مسجل الدخول")
        return
    
    await query.edit_message_text(f"⏳ جاري متابعة {count} حساب...")
    
    result = instagram_bot.mass_follow(count)
    
    if "error" in result:
        await query.edit_message_text(f"❌ {result['error']}")
    else:
        message = f"✅ <b>نتيجة المتابعة</b>\n\n"
        message += f"✓ تمت متابعة: {result.get('followed', 0)}\n"
        message += f"✗ فشل: {result.get('failed', 0)}\n"
        message += f"📊 إجمالي المستهدفين: {result.get('total', 0)}"
        await query.edit_message_text(message, parse_mode='HTML')

async def mass_follow(query, count: int):
    """رشق متابعين"""
    if not instagram_bot or not instagram_bot.is_logged_in:
        await query.edit_message_text("❌ البوت غير مسجل الدخول")
        return
    
    await query.edit_message_text(f"🔥 جاري رشق {count} متابع...")
    
    result = instagram_bot.mass_follow(count)
    
    if "error" in result:
        await query.edit_message_text(f"❌ {result['error']}")
    else:
        message = f"✅ <b>نتيجة الرشق</b>\n\n"
        message += f"✓ تمت متابعة: {result.get('followed', 0)}\n"
        message += f"✗ فشل: {result.get('failed', 0)}\n"
        message += f"📊 إجمالي المستهدفين: {result.get('total', 0)}"
        await query.edit_message_text(message, parse_mode='HTML')

async def show_status(query):
    """عرض حالة البوت"""
    if not instagram_bot:
        status = "❌ غير مسجل"
        username = "غير محدد"
    else:
        status = "✅ مسجل دخول" if instagram_bot.is_logged_in else "❌ غير مسجل"
        username = instagram_bot.username if instagram_bot.username else "غير محدد"
    
    message = f"ℹ️ <b>حالة البوت</b>\n\n"
    message += f"📱 حساب Instagram: @{username}\n"
    message += f"🔐 الحالة: {status}\n"
    if instagram_bot and instagram_bot.is_logged_in:
        message += f"📊 متابعات اليوم: {instagram_bot.followed_today}/{instagram_bot.max_follow_per_day}\n"
    message += f"🕐 آخر تحديث: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    
    await query.edit_message_text(message, parse_mode='HTML')

async def logout_bot(query):
    """تسجيل الخروج"""
    global instagram_bot
    if instagram_bot:
        instagram_bot.logout()
        instagram_bot = None
    await query.edit_message_text("✅ تم تسجيل الخروج بنجاح")

async def show_help(query):
    """عرض المساعدة"""
    message = (
        "🤖 <b>مساعدة البوت</b>\n\n"
        "📌 <b>الأوامر المتاحة:</b>\n"
        "/start - عرض القائمة الرئيسية\n"
        "/login - تسجيل الدخول إلى Instagram\n"
        "/logout - تسجيل الخروج\n"
        "/stats - عرض الإحصائيات\n"
        "/unfollow - إلغاء متابعة الحسابات التي لا تتابعك\n"
        "/follow - إضافة متابعين\n\n"
        "⚠️ <b>تحذيرات:</b>\n"
        "• لا تتجاوز 500 متابعة في اليوم\n"
        "• استخدم البوت بحذر لتجنب حظر الحساب\n"
        "• البوت يحفظ الجلسات لتجنب إعادة تسجيل الدخول"
    )
    await query.edit_message_text(message, parse_mode='HTML')

async def login_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """بدء عملية تسجيل الدخول"""
    await update.message.reply_text("📱 أرسل اسم المستخدم الخاص بـ Instagram:")
    return WAITING_USERNAME

async def get_username(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """استلام اسم المستخدم"""
    username = update.message.text.strip()
    context.user_data['instagram_username'] = username
    await update.message.reply_text("🔐 أرسل كلمة المرور:")
    return WAITING_PASSWORD

async def get_password(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """استلام كلمة المرور وتسجيل الدخول"""
    global instagram_bot
    
    username = context.user_data.get('instagram_username')
    password = update.message.text.strip()
    
    await update.message.reply_text("⏳ جاري تسجيل الدخول...")
    
    # إنشاء callback لإرسال الرسائل
    async def send_callback(msg):
        await update.message.reply_text(msg)
    
    instagram_bot = InstagramBot(callback=lambda msg: asyncio.create_task(send_callback(msg)))
    
    result = instagram_bot.login(username, password)
    
    if result == "2fa" or result == "challenge":
        context.user_data['waiting_for_code'] = True
        return WAITING_CODE
    elif result:
        await update.message.reply_text("✅ تم تسجيل الدخول بنجاح!")
        return ConversationHandler.END
    else:
        await update.message.reply_text("❌ فشل تسجيل الدخول. حاول مرة أخرى")
        return ConversationHandler.END

async def get_code(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """استلام كود التحقق"""
    code = update.message.text.strip()
    
    if instagram_bot:
        result = instagram_bot.submit_code(code)
        if result:
            await update.message.reply_text("✅ تم التحقق بنجاح!")
            return ConversationHandler.END
        else:
            await update.message.reply_text("❌ فشل التحقق. حاول مرة أخرى")
            return WAITING_CODE
    
    return ConversationHandler.END

async def follow_from_target(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """متابعة من حساب معين"""
    if not instagram_bot or not instagram_bot.is_logged_in:
        await update.message.reply_text("❌ البوت غير مسجل الدخول")
        return ConversationHandler.END
    
    target = update.message.text.strip()
    
    await update.message.reply_text(f"⏳ جاري متابعة متابعي @{target}...")
    result = instagram_bot.follow_from_account(target, 50)
    
    if "error" in result:
        await update.message.reply_text(f"❌ {result['error']}")
    else:
        message = f"✅ <b>نتيجة المتابعة من @{target}</b>\n\n"
        message += f"✓ تمت متابعة: {result.get('followed', 0)}\n"
        message += f"✗ فشل: {result.get('failed', 0)}"
        await update.message.reply_text(message, parse_mode='HTML')
    
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """إلغاء العملية"""
    await update.message.reply_text("❌ تم الإلغاء")
    return ConversationHandler.END

def main():
    """الدالة الرئيسية"""
    if not TELEGRAM_TOKEN:
        logger.error("TELEGRAM_TOKEN غير موجود")
        return
    
    if not ALLOWED_USERS:
        logger.warning("ALLOWED_USERS غير محدد")
    
    application = Application.builder().token(TELEGRAM_TOKEN).build()
    
    # محادثة تسجيل الدخول
    login_conv = ConversationHandler(
        entry_points=[
            CommandHandler("login", login_start),
            CallbackQueryHandler(button_handler, pattern="^login$")
        ],
        states={
            WAITING_USERNAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_username)],
            WAITING_PASSWORD: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_password)],
            WAITING_CODE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_code)],
        },
        fallbacks=[CommandHandler("cancel", cancel)]
    )
    
    # محادثة متابعة من حساب
    follow_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(button_handler, pattern="^follow_from$")],
        states={
            WAITING_FOLLOW_TARGET: [MessageHandler(filters.TEXT & ~filters.COMMAND, follow_from_target)],
        },
        fallbacks=[CommandHandler("cancel", cancel)]
    )
    
    application.add_handler(login_conv)
    application.add_handler(follow_conv)
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("stats", lambda u, c: show_stats(u.message)))
    application.add_handler(CallbackQueryHandler(button_handler))
    
    logger.info("بدء تشغيل البوت...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()