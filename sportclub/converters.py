"""Пользовательский конвертер пути (тема 1.6 презентации): год из четырёх цифр."""


class FourDigitYearConverter:
    regex = '[0-9]{4}'          # какой сегмент URL подходит

    def to_python(self, value):  # строка из URL -> аргумент представления
        return int(value)

    def to_url(self, value):     # аргумент -> строка для reverse() / {% url %}
        return '%04d' % value
