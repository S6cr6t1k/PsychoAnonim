from django.db import migrations, models
from django.utils import timezone

def seed(apps, schema_editor):
    Questionnaire = apps.get_model('core', 'Questionnaire')
    Question      = apps.get_model('core', 'Question')

    def mk_qn(code, title, version=1, is_active=True):
        obj, _ = Questionnaire.objects.get_or_create(
            code=code, version=version,
            defaults={'title': title, 'is_active': is_active, 'created_at': timezone.now()},
        )
        obj.is_active = is_active
        obj.title = title
        obj.save(update_fields=['title','is_active'])
        return obj

    def add_questions(qn, items):
        # очистити попередні питання цієї версії (якщо перезасіваємо)
        Question.objects.filter(questionnaire=qn).delete()
        bulk = []
        for i, text in enumerate(items, start=1):
            bulk.append(Question(
                questionnaire=qn, text=text, order=i,
                qtype='likert', meta={}
            ))
        Question.objects.bulk_create(bulk)

    # daily_checkin
    daily = mk_qn('daily_checkin', 'Щоденний чек-ін', version=1, is_active=True)
    add_questions(daily, [
        'Настрій (0–10)',
        'Стрес (0–10)',
        'Енергія (0–10)',
        'Сон, годин (0–24)',
    ])

    # GAD-7
    gad7 = mk_qn('gad7', 'GAD-7', version=1, is_active=True)
    add_questions(gad7, [
        'Відчуття нервозності, тривоги або на межі',
        'Нездатність зупинити або контролювати занепокоєння',
        'Надмірне занепокоєння про різні речі',
        'Складність розслабитися',
        'Неспокійність настільки, що важко сидіти на місці',
        'Легко дратуєтесь або стаєте нестриманими',
        'Відчуття страху, ніби щось страшне може статися',
    ])

    # PHQ-9
    phq9 = mk_qn('phq9', 'PHQ-9', version=1, is_active=True)
    add_questions(phq9, [
        'Мало інтересу чи радості від занять',
        'Поганий настрій, пригніченість чи безнадійність',
        'Проблеми зі сном (заснути/прокидання/надмірний сон)',
        'Втомлюваність або брак енергії',
        'Поганий апетит або переїдання',
        'Незадоволеність собою, відчуття провини або невдачі',
        'Проблеми з концентрацією уваги',
        'Занадто повільні рухи чи мова або навпаки неспокій',
        'Думки про те, що краще померти або завдати собі шкоди',
    ])

def unseed(apps, schema_editor):
    Questionnaire = apps.get_model('core', 'Questionnaire')
    Questionnaire.objects.filter(code__in=['daily_checkin','gad7','phq9']).delete()

class Migration(migrations.Migration):

    dependencies = [
        ('core', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
