from django import template
from question_bank.services.question_quality import clean_question_text, format_math_expressions

register = template.Library()


@register.filter(name='format_math')
def format_math(value: str) -> str:
    """Clean boilerplate/PDF math glitches and add KaTeX delimiters for display."""
    if not value:
        return ''
    return format_math_expressions(clean_question_text(str(value)))
