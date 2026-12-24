import re
from aiogram import Router, F, types
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, ReplyKeyboardRemove
from aiogram.utils.keyboard import InlineKeyboardBuilder
from datetime import datetime, timedelta, timezone

from app.bot.fsm import BookingState
from app.bot.utils.api_client import api_client
from app.bot.keycads.client import client_keyboards
from app.bot.keycads.shedule import schedule_funcs


router = Router()


@router.callback_query(F.data == "start_booking")
async def start_booking(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()

    barbers = await api_client.get_active_barbers()

    await state.set_state(BookingState.choose_barber)

    markup = client_keyboards.get_barbers_keyboards(barbers)

    await callback.message.edit_text(
        text="Выберите мастера",
        reply_markup=markup
    )


@router.callback_query(BookingState.choose_barber, F.data.startswith("barber_"))
async def barber_selected(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()

    barber_id = int(callback.data.split("_")[1])

    services = await api_client.get_all_active_services()

    await state.update_data(barber_id=barber_id)
    await state.set_state(BookingState.choose_service)

    markup = client_keyboards.get_services_keyboards(services)

    await callback.message.edit_text(
        text="Выберите услугу",
        reply_markup=markup
    )


@router.callback_query(BookingState.choose_service, F.data.startswith("service_"))
async def service_selected(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()

    dates_payload = schedule_funcs.get_dates_payload()

    service_id = int(callback.data.split("_")[1])
    service = await api_client.get_service_by_id(service_id)

    if not service or not service.get("is_active"):
        await callback.message.answer("⚠️ Ошибка: Выбранная услуга не найдена в системе или недоступна, выберите другую.")
        return
    
    duration_min = service["duration_min"]

    await state.update_data(service_id=service_id, duration_min=duration_min)
    await state.set_state(BookingState.choose_date)

    markup = client_keyboards.get_dates_keyboards(dates_payload)

    await callback.message.edit_text(
        text="Выберите дату",
        reply_markup=markup
    )


@router.callback_query(BookingState.choose_date, F.data.startswith("date_"))
async def date_selected(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()

    selected_date = callback.data.split("_")[1]

    date_obj = datetime.strptime(selected_date, "%Y-%m-%d").date()
    
    user_data = await state.get_data()
    duration_min = user_data.get("duration_min")
    barber_id = user_data.get("barber_id")

    available_slots = await api_client.get_available_time(
        duration_min=duration_min,
        barber_id=barber_id,
        target_data=date_obj
    )

    await state.update_data(selected_date=selected_date)
    await state.set_state(BookingState.choose_time)

    markup = client_keyboards.get_times_keyboards(available_slots)

    await callback.message.edit_text(
        text="Выберите время",
        reply_markup=markup
    )


@router.callback_query(BookingState.choose_time, F.data.startswith("time_"))
async def time_selected(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()

    selected_time = callback.data.split("_")[1]

    await state.update_data(selected_time=selected_time)
    await state.set_state(BookingState.get_name)

    await callback.message.answer("Введите ваше имя для записи:")


@router.message(BookingState.get_name, F.text)
async def name_selected(message: Message, state: FSMContext):
    client_name = message.text

    await state.update_data(customer_name=client_name)
    await state.set_state(BookingState.get_phone)

    markup = client_keyboards.get_phone_keyboard()

    await message.answer(
        text=f"Принят, {client_name}! Теперь отправьте ваш номер телефона, нажав на кнопку ниже:",
        reply_markup=markup
    )


async def finalize_booking(message: Message, state: FSMContext, customer_phone: str):
    cleaned = re.sub(r"[^\d+]", "", customer_phone)
    
    if not cleaned.startswith("+"):
        cleaned = f"+{cleaned}"
    
    customer_phone = cleaned

    customer_tg_id = message.from_user.id

    user_data = await state.get_data()
    customer_name = user_data.get("customer_name")
    barber_id = user_data.get("barber_id")
    service_id = user_data.get("service_id")
    selected_date = user_data.get("selected_date") 
    selected_time = user_data.get("selected_time") 

    salon_tz = timezone(timedelta(hours=3))
    start_at_datetime = datetime.fromisoformat(f"{selected_date}T{selected_time}:00").replace(tzinfo=salon_tz)

    appointment = await api_client.create_appointment(
        customer_tg_id=customer_tg_id,
        customer_name=customer_name,
        customer_phone=customer_phone,
        barber_id=barber_id,
        service_id=service_id,
        start_at=start_at_datetime
    )

    if not appointment:
        await message.answer(
            "❌ Что-то пошло не так при создании записи.\n"
            "Пожалуйста, попробуйте начать заново с помощью команды /start.",
            reply_markup=ReplyKeyboardRemove()
        )
        await state.clear()

        return

    try:
        barber = await api_client.get_barber_by_id(barber_id)
        service = await api_client.get_service_by_id(service_id)

        if barber and barber.get("tg_id"):
            service_title = service.get("title") if service else "Услуга" 
            push_text = (
                f"🔔 <b>НОВАЯ ЗАПИСЬ!</b>\n\n"
                f"📅 <b>Дата:</b> {selected_date}\n"
                f"⏰ <b>Время:</b> {selected_time}\n"
                f"✂️ <b>Услуга:</b> {service_title}\n"
                f"👤 <b>Клиент:</b> {customer_name}\n"
                f"📞 <b>Телефон:</b> {customer_phone}"
            )

            await message.bot.send_message(
                chat_id=barber.get("tg_id"),
                text=push_text,
                parse_mode="HTML"
            )
    except Exception as e:
        print(f"⚠️ Не удалось отправить push-уведомление мастеру {barber_id}: {e}")

    await state.clear()

    await message.answer(
        text=f"🎉 {customer_name}, ты успешно записан!\n\n"
             f"📅 Дата: {selected_date}\n"
             f"⏰ Время: {selected_time}\n\n"
             "Ждем тебя в барбершопе! 🙌",
        reply_markup=ReplyKeyboardRemove()
    )

    await message.answer(
        text="Главное меню. Выберите действие:",
        reply_markup=client_keyboards.get_client_menu_keyboard()
    )


@router.message(BookingState.get_phone, F.contact)
async def phone_contact_selected(message: Message, state: FSMContext):
    customer_phone = message.contact.phone_number 
    await finalize_booking(message, state, customer_phone)


@router.message(BookingState.get_phone, F.text)
async def phone_text_selected(message: Message, state: FSMContext):
    cleaned_phone = re.sub(r"[\s\-\(\)]", "", message.text.strip())
    
    if not re.match(r"^\+?\d{9,15}$", cleaned_phone):
        await message.answer(
            "❌ Неверный формат номера.\n"
            "Нажмите на кнопку <b>«📱 Отправить номер телефона»</b> ниже или введите его вручную (например, <code>+375291234567</code>):",
            parse_mode="HTML"
        )
        return

    await finalize_booking(message, state, cleaned_phone)


@router.callback_query(BookingState.choose_service, F.data == "back_to_barbers")
async def back_to_barbers(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()
    
    await state.set_state(BookingState.choose_barber)
    
    barbers = await api_client.get_active_barbers()
    markup = client_keyboards.get_barbers_keyboards(barbers)
    
    await callback.message.edit_text(
        text="Выберите мастера:",
        reply_markup=markup
    )


@router.callback_query(BookingState.choose_date, F.data == "back_to_services")
async def back_to_services(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()
    
    await state.set_state(BookingState.choose_service)
    
    services = await api_client.get_all_active_services()
    markup = client_keyboards.get_services_keyboards(services)
    
    await callback.message.edit_text(
        text="Выберите услугу:",
        reply_markup=markup
    )


@router.callback_query(BookingState.choose_time, F.data == "back_to_dates")
async def back_to_date(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()

    await state.set_state(BookingState.choose_date)

    dates_payload = schedule_funcs.get_dates_payload()
    markup = client_keyboards.get_dates_keyboards(dates_payload)

    await callback.message.edit_text(
        text="Выберите дату",
        reply_markup=markup
    )


@router.callback_query(F.data == "cancel_booking")
async def cancel_booking(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer("Запись отменена ❌")
    
    await state.clear()
    
    await callback.message.edit_text(
        text="Запись отменена. Вы вернулись в главное меню. Выберите действие:",
        reply_markup=client_keyboards.get_client_menu_keyboard()
    )



@router.callback_query(F.data == "my_appointments")
async def view_my_appointments(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()

    customer_tg_id = str(callback.from_user.id)

    appointments = await api_client.get_appointments_by_tg_id(customer_tg_id)

    if not appointments:
        builder = InlineKeyboardBuilder()
        builder.button(text="⬅️ В главное меню", callback_data="back_to_main_menu")

        await callback.message.edit_text(
            text="📋 У тебя пока нет активных записей в наш барбершоп.",
            reply_markup=builder.as_markup()
        )

        return

    STATUS_MAPPER = {
        "pending": "🟢 Запись подтверждена",
        "confirmed": "🟢 Подтверждена",
        "cancelled": "❌ Отменена",
        "no_show": "✨ Завершена",
        "completed": "✅ Завершена" 
    }

    text = "<b>📋 ТВОИ ЗАПИСИ:</b>\n\n"
    active_bookings = []

    for app in appointments:
        if app["status"] == "cancelled" or app["status"] == "completed":
            continue

        active_bookings.append(app)

    if not active_bookings:
        text = "📋 У тебя нет активных записей на ближайшее время."

        builder = InlineKeyboardBuilder()
        builder.button(text="⬅️ В главное меню", callback_data="back_to_main_menu")
        builder.adjust(1)
    
        await callback.message.edit_text(
            text=text,
            reply_markup=builder.as_markup(),
            parse_mode="HTML"
        )

        return
    
    for idx, app in enumerate(active_bookings, 1):
        start_at_dt = datetime.fromisoformat(app["start_at"]).astimezone(timezone(timedelta(hours=3)))
        date_str = start_at_dt.strftime("%d.%m.%Y")
        time_str = start_at_dt.strftime("%H:%M")
        
        ru_status = STATUS_MAPPER.get(app["status"], "Неизвестный статус")
        
        text += (
            f"{idx}. 📅 <b>Дата:</b> {date_str}\n"
            f"   ⏰ <b>Время:</b> {time_str}\n"
            f"   🆔 <b>Номер брони:</b> #{app['id']}\n"
            f"   📊 <b>Статус:</b> {ru_status}\n\n"
        )

    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ В главное меню", callback_data="back_to_main_menu")
    builder.adjust(1)

    await callback.message.edit_text(
        text=text,
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )


@router.callback_query(F.data == "service_list")
async def view_service_list(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()

    services = await api_client.get_all_active_services()

    if not services:
        await callback.message.answer("📋 Прайс-лист сейчас пуст. Мы скоро добавим услуги!")
        return
    
    text = "<b>✂️ НАШ ПРАЙС-ЛИСТ:</b>\n\n"
    
    for idx, service in enumerate(services, 1):
        price_rub = service['price'] / 100  
        text += (
            f"{idx}. <b>{service['title']}</b>\n"
            f"   ⏳ Длительность: {service['duration_min']} мин.\n"
            f"   💰 Стоимость: {price_rub:.0f} руб.\n\n"
        )

    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ В главное меню", callback_data="back_to_main_menu")
    
    await callback.message.edit_text(
        text=text,
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )


@router.callback_query(F.data == "back_to_main_menu")
async def back_to_main_menu(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()
    await state.clear()

    user_name = callback.from_user.first_name
    await callback.message.edit_text(
        text=f"Привет, {user_name}! 👋\nВы вернулись в главное меню. Выберите действие:",
        reply_markup=client_keyboards.get_client_menu_keyboard()
    )


@router.callback_query(F.data == "barbers_contacts")
async def view_barbers_contacts(callback: types.CallbackQuery):
    await callback.answer()

    barbers = await api_client.get_active_barbers()

    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ В главное меню", callback_data="back_to_main_menu")

    if not barbers:
        await callback.message.edit_text(
            text="📞 Список мастеров пока пуст.",
            reply_markup=builder.as_markup()
        )
        return

    text = "<b>📞 НАШИ МАСТЕРА:</b>\n\n"
    for b in barbers:
        text += f"💈 <b>{b['name']}</b>\n📱 {b['phone']}\n\n"

    await callback.message.edit_text(
        text=text,
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )
