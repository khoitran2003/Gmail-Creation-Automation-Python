"""
Centralized selector registry for Google Account signup flow (DrissionPage syntax).

Notes for maintenance:
- DrissionPage supports `@attr=val`, `#id`, `css:...`, `xpath:...`, and `text:...`.
- Each entry groups locators by step so UI changes can be updated in one place.
- Multi-language fallbacks (English & Vietnamese) are included for text-based buttons.
"""

COMMON_SELECTORS = {
    # Primary "Next" / "Tiếp theo" action buttons across signup steps
    "next_buttons": [
        "css:div#accountDetailsNext button",
        "css:div#collectNameNext button",
        "css:div#birthdaygenderNext button",
        "css:button.VfPpkd-LgbsSe",
        "xpath://button[.//span[contains(text(), 'Next') or contains(text(), 'Tiếp theo')]]",
    ],
    # Final Terms & Privacy agreement buttons
    "agree_buttons": [
        "xpath://button[.//span[contains(text(), 'I agree') or contains(text(), 'Tôi đồng ý')]]",
        "xpath://button[contains(., 'I agree') or contains(., 'Tôi đồng ý')]",
        "xpath://button[.//span[contains(text(), 'Agree') or contains(text(), 'Đồng ý')]]",
        "xpath://button[contains(., 'Agree') or contains(., 'Đồng ý')]",
    ],
}

NAME_STEP_SELECTORS = {
    "first_name": "@name=firstName",
    "last_name": "@name=lastName",
}

BIRTHDAY_GENDER_STEP_SELECTORS = {
    "month_dropdown": "#month",
    # Format with integer month 1..12
    "month_option_xpath": "xpath://li[@role='option' and @data-value='{month}']",
    "day_input": "#day",
    "year_input": "#year",
    "gender_dropdown": "#gender",
    # Google's internal data-value codes on custom dropdowns (1=Female, 2=Male, 3=Rather not say)
    "gender_data_values": {
        "female": "2",
        "male": "1",
        "other": "3",
    },
    "gender_option_by_value_xpath": "xpath://li[@role='option' and @data-value='{value}']",
    # Fallback text labels if data-value attributes change
    "gender_text_fallbacks": {
        "male": ["Male", "Nam"],
        "female": ["Female", "Nữ"],
        "other": ["Rather not say", "Không muốn trả lời"],
    },
}

USERNAME_STEP_SELECTORS = {
    # Option to create a custom Gmail address when Google suggests pre-made addresses
    "create_own_options": [
        "css:[jsname='CeL6Qc']",
        "xpath://div[@role='radio' and .//*[contains(text(), 'own Gmail') or contains(text(), 'riêng bạn')]]",
        "xpath://div[contains(text(), 'Create your own Gmail address') or contains(text(), 'Tạo địa chỉ Gmail của riêng bạn')]",
        "xpath://*[@role='radio' or @role='button'][contains(., 'own Gmail') or contains(., 'riêng bạn')]",
    ],
    "username_input": "@name=Username",
    "username_inputs": [
        "@name=Username",
        "css:input[name='Username']",
        "css:input[aria-label*='Username']",
        "css:input[aria-label*='Tên người dùng']",
        "css:input[aria-label*='Create a Gmail address']",
        "css:input[aria-label*='Tạo địa chỉ Gmail']",
    ],
    # Error container shown when username is already taken or invalid
    "username_error": "css:div[jsname='B34EJ'], div.o6cuMc, div.Ekjuhf",
}

PASSWORD_STEP_SELECTORS = {
    "password_input": "@name=Passwd",
    "confirm_password_input": "@name=PasswdAgain",
}

VERIFICATION_AND_SKIP_SELECTORS = {
    # Phone verification input (indicates phone step is active)
    "phone_input": "#phoneNumberId",
    # Optional skip buttons on phone or recovery email steps
    "skip_buttons": [
        "xpath://button[.//span[normalize-space()='Skip' or normalize-space()='Bỏ qua']]",
        "xpath://button[.//span[contains(text(), 'Not now') or contains(text(), 'Để sau')]]",
    ],
    # Alternative verification option (logged / handled safely without brute-forcing)
    "try_another_way_buttons": [
        "xpath://button[.//span[contains(text(), 'Try another way') or contains(text(), 'Thử cách khác')]]",
    ],
    # Active/visible CAPTCHA challenge indicators (excludes passive [data-sitekey] widgets)
    "captcha_indicators": [
        "css:iframe[src*='recaptcha/api2/bframe']",
        "css:iframe[src*='hcaptcha.com']",
        "css:#captchaimg",
        "css:input[name='ca']",
        "css:div.rc-imageselect",
    ],
}

SELECTOR_REGISTRY = {
    "common": COMMON_SELECTORS,
    "name": NAME_STEP_SELECTORS,
    "birthday_gender": BIRTHDAY_GENDER_STEP_SELECTORS,
    "username": USERNAME_STEP_SELECTORS,
    "password": PASSWORD_STEP_SELECTORS,
    "verification": VERIFICATION_AND_SKIP_SELECTORS,
}
