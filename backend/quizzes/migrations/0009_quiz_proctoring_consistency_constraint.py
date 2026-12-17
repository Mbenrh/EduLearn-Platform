from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("quizzes", "0008_quizattempt_proctoring_review"),
    ]

    operations = [
        migrations.AddConstraint(
            model_name="quiz",
            constraint=models.CheckConstraint(
                condition=(
                    models.Q(proctoring_required=False)
                    | models.Q(proctoring_enabled=True)
                ),
                name="quiz_required_implies_proctoring_enabled",
            ),
        ),
    ]
