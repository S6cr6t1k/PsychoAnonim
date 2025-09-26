from django.db import models
from django.utils import timezone
import random, string

# генератор коротких кодов
def short_code(n):
    alphabet = string.ascii_lowercase + string.digits
    return ''.join(random.choice(alphabet) for _ in range(n))

class Participant(models.Model):
    pid = models.CharField(max_length=5, unique=True, editable=False)
    delete_token = models.CharField(max_length=5, unique=True)
    created_at = models.DateTimeField(default=timezone.now)

    @classmethod
    def create_with_token(cls):
        # pid: 3–5 символов
        pid = short_code(random.choice([3, 4, 5]))
        while cls.objects.filter(pid=pid).exists():
            pid = short_code(random.choice([3, 4, 5]))

        # delete_token: 3–5 символов
        token = short_code(random.choice([3, 4, 5]))
        while cls.objects.filter(delete_token=token).exists():
            token = short_code(random.choice([3, 4, 5]))

        return cls.objects.create(pid=pid, delete_token=token)

    def __str__(self):
        return self.pid

class Questionnaire(models.Model):
    code = models.SlugField()
    version = models.IntegerField(default=1)
    title = models.CharField(max_length=120)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = ('code', 'version')

    def __str__(self):
        return f"{self.code} v{self.version}"

class Question(models.Model):
    questionnaire = models.ForeignKey(Questionnaire, on_delete=models.CASCADE, related_name='questions')
    text = models.CharField(max_length=500)
    order = models.PositiveIntegerField()
    qtype = models.CharField(max_length=20, default='likert')  # 'likert','int','text','single','multi'
    meta = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['order']

class Submission(models.Model):
    participant = models.ForeignKey(Participant, on_delete=models.SET_NULL, null=True, blank=True)
    questionnaire = models.ForeignKey(Questionnaire, on_delete=models.PROTECT)
    created_at = models.DateTimeField(default=timezone.now)

    mood = models.IntegerField(null=True, blank=True)
    stress = models.IntegerField(null=True, blank=True)
    energy = models.IntegerField(null=True, blank=True)
    sleep_hours = models.FloatField(null=True, blank=True)

    tags = models.JSONField(default=list, blank=True)
    comment = models.TextField(blank=True, default='')
    meta = models.JSONField(default=dict, blank=True)

    def __str__(self):
        return f"S#{self.pk} {self.questionnaire.code} by {self.participant_id}"

class Answer(models.Model):
    submission = models.ForeignKey(Submission, on_delete=models.CASCADE, related_name='answers')
    question = models.ForeignKey(Question, on_delete=models.PROTECT)
    value = models.JSONField()
