from django.contrib import admin
from .models import Participant, Questionnaire, Question, Submission, Answer

class QuestionInline(admin.TabularInline):
    model = Question
    extra = 0

@admin.register(Questionnaire)
class QuestionnaireAdmin(admin.ModelAdmin):
    list_display = ('code','version','title','is_active')
    inlines = [QuestionInline]

admin.site.register(Participant)
admin.site.register(Submission)
admin.site.register(Answer)
