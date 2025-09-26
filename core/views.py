import json, hashlib
from django.http import JsonResponse, HttpResponseBadRequest, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views import View
from django.shortcuts import render
from django.db import transaction
from django.db.models import Avg, Count
from django.db.models.functions import TruncDate, TruncWeek, ExtractHour, ExtractWeekDay
from .models import Participant, Questionnaire, Question, Submission, Answer

def index(request):
    return render(request, 'index.html')

def checkin_page(request):
    qs = Questionnaire.objects.filter(code='daily_checkin', is_active=True).order_by('-version').first()
    questions = list(qs.questions.all()) if qs else []
    return render(request, 'checkin.html', {'questionnaire': qs, 'questions': questions})

def daily_page(request):
    return render(request, 'daily.html')

def _json_body(request):
    try:
        return json.loads(request.body.decode('utf-8') or '{}')
    except Exception:
        return None
    
@csrf_exempt
def api_participants(request):
    if request.method != 'POST':
        return HttpResponseBadRequest('POST only')
    p = Participant.create_with_token()
    return JsonResponse({'id': p.id, 'pid': p.pid, 'delete_token': p.delete_token}, status=201)

def api_questionnaires(request):
    active = request.GET.get('active')
    code = request.GET.get('code')

    qs = Questionnaire.objects.all()
    if active in ['1', 'true', 'True']:
        qs = qs.filter(is_active=True)
    if code:
        qs = qs.filter(code=code)

    data = []
    for qn in qs.order_by('code', '-version'):
        data.append({
            'id': qn.id,                        
            'code': qn.code,
            'version': qn.version,
            'title': qn.title,
            'is_active': qn.is_active,
            'questions': [
                {
                    'id': q.id,
                    'text': q.text,
                    'order': q.order,
                    'qtype': q.qtype,
                    'meta': q.meta
                }
                for q in qn.questions.all()
            ]
        })
    return JsonResponse(data, safe=False)

@csrf_exempt
def api_submissions(request):
    if request.method != 'POST':
        return HttpResponseBadRequest('POST only')

    body = _json_body(request)
    if body is None:
        return HttpResponseBadRequest('Invalid JSON')

    participant_id   = body.get('participant')
    pid_code         = (body.get('pid') or '').strip()
    questionnaire_id = body.get('questionnaire')
    mood        = body.get('mood')
    stress      = body.get('stress')
    energy      = body.get('energy')
    sleep_hours = body.get('sleep_hours')
    tags        = body.get('tags') or []
    comment     = body.get('comment') or ''
    answers_in  = body.get('answers') or []

    # обов’язкові
    if not questionnaire_id:
        return HttpResponseBadRequest('questionnaire is required')
    if not isinstance(answers_in, list) or not answers_in:
        return HttpResponseBadRequest('answers must be non-empty list')

    # діапазони (якщо передані)
    for fld, val, lo, hi in [('mood', mood, 0, 10),
                             ('stress', stress, 0, 10),
                             ('energy', energy, 0, 10)]:
        if val is not None:
            try:
                iv = int(val)
            except Exception:
                return HttpResponseBadRequest(f'{fld} must be int {lo}..{hi}')
            if not (lo <= iv <= hi):
                return HttpResponseBadRequest(f'{fld} must be {lo}..{hi}')
    if sleep_hours is not None:
        try:
            fh = float(sleep_hours)
        except Exception:
            return HttpResponseBadRequest('sleep_hours must be number 0..24')
        if not (0.0 <= fh <= 24.0):
            return HttpResponseBadRequest('sleep_hours must be 0..24')

    # анкета
    try:
        qn = Questionnaire.objects.get(id=questionnaire_id)
    except Questionnaire.DoesNotExist:
        return HttpResponseBadRequest('Invalid questionnaire')

    participant_obj = None
    if participant_id:
        participant_obj = Participant.objects.filter(id=participant_id).first()
    elif pid_code:
        participant_obj = Participant.objects.filter(pid=pid_code).first()

    # перевірка, що питання належать саме цій анкеті
    question_map = {q.id: q for q in qn.questions.all()}
    bulk_pairs = []
    for a in answers_in:
        if not isinstance(a, dict) or 'question' not in a or 'value' not in a:
            return HttpResponseBadRequest('each answer must have question and value')
        try:
            qid = int(a['question'])
        except Exception:
            return HttpResponseBadRequest(f'invalid question id: {a.get("question")}')
        q = question_map.get(qid)
        if not q:
            return HttpResponseBadRequest(f'question {qid} not in questionnaire {qn.id}')
        bulk_pairs.append((q, a['value']))

    with transaction.atomic():
        sub = Submission.objects.create(
            participant=participant_obj,
            questionnaire=qn,
            mood=mood, stress=stress, energy=energy,
            sleep_hours=sleep_hours, tags=tags, comment=comment,
        )
        Answer.objects.bulk_create([
            Answer(submission=sub, question=q, value=val) for q, val in bulk_pairs
        ])

        # підрахунок сум для phq9/gad7
        if qn.code in ('phq9', 'gad7'):
            total = 0
            for _, val in bulk_pairs:
                try:
                    total += int(val)
                except Exception:
                    pass
            meta = sub.meta or {}
            meta[f'{qn.code}_sum'] = total
            sub.meta = meta
            sub.save(update_fields=['meta'])

    return JsonResponse(
        {'id': sub.id, 'created_at': sub.created_at.isoformat(), 'meta': sub.meta},
        status=201
    )

def api_me_summary(request):
    pid = request.GET.get('pid')
    if not pid:
        return HttpResponseBadRequest('pid required')
    try:
        p = Participant.objects.get(pid=pid)
    except Participant.DoesNotExist:
        return JsonResponse({'detail':'unknown pid'}, status=404)
    qs = (Submission.objects.filter(participant=p)
          .annotate(day=TruncDate('created_at'))
          .values('day')
          .annotate(Настрій=Avg('mood'), Стресс=Avg('stress'), Енергія=Avg('energy'), Сон=Avg('sleep_hours'), ID=Count('id'))
          .order_by('day'))
    return JsonResponse(list(qs), safe=False)

def api_me_scores(request):
    pid = request.GET.get('pid')
    if not pid:
        return HttpResponseBadRequest('pid required')

    try:
        p = Participant.objects.get(pid=pid)
    except Participant.DoesNotExist:
        return JsonResponse({
            'phq9_sum': None, 'phq9_date': None,
            'gad7_sum': None, 'gad7_date': None,
        })

    phq = (Submission.objects
           .filter(participant=p, questionnaire__code='phq9')
           .exclude(meta__phq9_sum=None)
           .order_by('-created_at')
           .values('meta', 'created_at')
           .first())

    gad = (Submission.objects
           .filter(participant=p, questionnaire__code='gad7')
           .exclude(meta__gad7_sum=None)
           .order_by('-created_at')
           .values('meta', 'created_at')
           .first())

    return JsonResponse({
        'phq9_sum': (phq or {}).get('meta', {}).get('phq9_sum'),
        'phq9_date': (phq or {}).get('created_at'),
        'gad7_sum': (gad or {}).get('meta', {}).get('gad7_sum'),
        'gad7_date': (gad or {}).get('created_at'),
    })



@csrf_exempt
def api_me_delete(request):  # ← помечаем exempt
    if request.method not in ('DELETE', 'POST'):
        return HttpResponseBadRequest('DELETE or POST only')
    body = _json_body(request)
    if body is None:
        return HttpResponseBadRequest('Invalid JSON')
    pid   = (body.get('pid') or '').strip()
    token = (body.get('delete_token') or '').strip()
    if not pid or not token:
        return HttpResponseBadRequest('pid and delete_token required')
    try:
        p = Participant.objects.get(pid=pid)
    except Participant.DoesNotExist:
        return JsonResponse({'detail': 'unknown pid'}, status=404)
    if p.delete_token != token:
        return JsonResponse({'detail': 'invalid token'}, status=403)
    Submission.objects.filter(participant=p).delete()
    p.delete()
    return HttpResponse(status=204)

def api_stats_daily(request):
    qs = (Submission.objects
          .annotate(day=TruncDate('created_at'))
          .values('day')
          .annotate(Настрій=Avg('mood'), Стресс=Avg('stress'), Енергія=Avg('energy'), Сон=Avg('sleep_hours'), ID=Count('id'))
          .order_by('day'))
    return JsonResponse(list(qs), safe=False)

class WeeklyStatsView(View):
    def get(self, request):
        qs = (
            Submission.objects
            .annotate(week=TruncWeek('created_at'))
            .values('week')
            .annotate(
                Настрій=Avg('mood'),
                Стресс=Avg('stress'),
                ID=Count('id')
            )
            .order_by('week')
        )
        return JsonResponse(list(qs), safe=False)

def api_stats_heatmap(request):
    qs = (Submission.objects
          .annotate(dow=ExtractWeekDay('created_at'), hour=ExtractHour('created_at'))
          .values('dow','hour')
          .annotate(Настрій=Avg('mood'), Стресс=Avg('stress'), Енергія=Avg('energy'), Сон=Avg('sleep_hours'), ID=Count('id'))
          .order_by('dow','hour'))
    return JsonResponse(list(qs), safe=False)


def questionnaires_page(request):
    return render(request, 'questionnaires.html')


def summary_page(request):
    return render(request, 'summary.html')


def scores_page(request):
    return render(request, 'scores.html')


def weekly_page(request):
    return render(request, 'weekly.html')


def heatmap_page(request):
    return render(request, 'heatmap.html')


def questionnaire_page(request, code):
    return render(request, 'q_form.html', {'code': code})
