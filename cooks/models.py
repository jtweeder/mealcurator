from django.db import models
from django.contrib.auth.models import User
from meals.models import mstr_recipe, meal_item
from mealcurator import choices


class plan(models.Model):
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    name = models.CharField('Meal Plan Name', max_length=255)
    description = models.CharField('Meal Plan Description', max_length=500,
                                   null=True, blank=True)
    date_created = models.DateTimeField(auto_now=True)
    soft_delete = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class plan_meal(models.Model):
    meal = models.ForeignKey(mstr_recipe, on_delete=models.CASCADE)
    plan = models.ForeignKey(plan, on_delete=models.CASCADE,
                             related_name='meals_on_plan')
    date_added = models.DateTimeField(auto_now=True)
    review = models.SmallIntegerField(default=0)

    def __str__(self):
        return self.meal.title

    class Meta:
        unique_together = ['meal', 'plan']


class plan_list(models.Model):
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    plan = models.ForeignKey(plan, on_delete=models.CASCADE)
    meal = models.ForeignKey(mstr_recipe, on_delete=models.CASCADE)
    item = models.ForeignKey(meal_item, on_delete=models.CASCADE)
    qty = models.DecimalField(default=1, max_digits=8, decimal_places=3)
    uom = models.CharField('Unit of Measure', max_length=2,
                           choices=choices.uoms, default='qt')
    got = models.BooleanField(default=False)

    class Meta:
        ordering = ['plan', 'meal', 'item']


class plan_meal_calendar(models.Model):
    section_presets = [
        ('bk', 'Breakfast'),
        ('lu', 'Lunch'),
        ('di', 'Dinner'),
        ('sd', 'Side'),
        ('sn', 'Snack'),
        ('de', 'Dessert'),
        ('ot', 'Other'),
    ]

    plan = models.ForeignKey(plan, on_delete=models.CASCADE,
                             related_name='calendar_entries')
    plan_meal = models.ForeignKey(plan_meal, on_delete=models.CASCADE,
                                  related_name='calendar_entries')
    scheduled_date = models.DateField(db_index=True)
    section_preset = models.CharField(max_length=2,
                                      choices=section_presets,
                                      null=True,
                                      blank=True)
    section_label = models.CharField(max_length=64, null=True, blank=True)
    date_created = models.DateTimeField(auto_now_add=True)
    date_updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['scheduled_date', 'id']
        indexes = [
            models.Index(fields=['plan', 'scheduled_date']),
        ]

    def __str__(self):
        return f'{self.plan_meal.meal.title} @ {self.scheduled_date}'

    def display_section(self):
        if self.section_label:
            return self.section_label
        if self.section_preset:
            return self.get_section_preset_display()
        return ''


class plan_calendar_placeholder(models.Model):
    plan = models.ForeignKey(plan, on_delete=models.CASCADE,
                             related_name='calendar_placeholders')
    placeholder_date = models.DateField(db_index=True)
    label = models.CharField(max_length=120)
    date_created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['placeholder_date', 'date_created', 'id']
        indexes = [
            models.Index(fields=['plan', 'placeholder_date']),
        ]

    def __str__(self):
        return f'Note: {self.label} @ {self.placeholder_date}'
