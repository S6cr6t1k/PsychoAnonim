from django.contrib import admin
from django.urls import path
from core import views as v
from core.views import WeeklyStatsView

urlpatterns = [
    path('q/<slug:code>/', v.questionnaire_page, name='questionnaire_page'),

    path('heatmap/', v.heatmap_page, name='heatmap'),
    path('weekly/', v.weekly_page, name='weekly'),
    path('scores/', v.scores_page, name='scores'),
    path('summary/', v.summary_page, name='summary'),
    path('questionnaires/', v.questionnaires_page, name='questionnaires'),
    path('admin/', admin.site.urls),

    path('', v.index, name='index'),
    path('daily/', v.daily_page, name='daily_page'),
    path('checkin/', v.checkin_page, name='checkin_page'),

    path('api/participants/', v.api_participants, name='api_participants'),
    path('api/questionnaires/', v.api_questionnaires, name='api_questionnaires'),
    path('api/submissions/', v.api_submissions, name='api_submissions'),
    path('api/me/summary', v.api_me_summary, name='api_me_summary'),
    path('api/me/scores', v.api_me_scores, name='api_me_scores'),
    path('api/me/delete', v.api_me_delete, name='api_me_delete'),
    path('api/stats/daily', v.api_stats_daily, name='api_stats_daily'),
    path('api/stats/weekly', WeeklyStatsView.as_view(), name='api_stats_weekly'),
    path('api/stats/heatmap', v.api_stats_heatmap, name='api_stats_heatmap'),
]
