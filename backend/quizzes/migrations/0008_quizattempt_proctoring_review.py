from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("quizzes", "0007_quiz_proctoring_attempt_fields"),
    ]

    operations = [
        migrations.AddField(
            model_name="quizattempt",
            name="proctoring_review_status",
            field=models.CharField(
                choices=[
                    ("not_required", "Not required"),
                    ("pending", "Pending human review"),
                    ("reviewed", "Reviewed"),
                ],
                default="not_required",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="quizattempt",
            name="proctoring_review_outcome",
            field=models.CharField(blank=True, default="", max_length=500),
        ),
        migrations.AddField(
            model_name="quizattempt",
            name="proctoring_review_note",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="quizattempt",
            name="proctoring_reviewed_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="quizattempt",
            name="proctoring_reviewed_by",
            field=models.ForeignKey(
                blank=True,
                limit_choices_to={"role__in": ["ENSEIGNANT", "ADMIN"]},
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="proctoring_reviews",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]
