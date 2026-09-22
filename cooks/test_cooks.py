from django.test import RequestFactory, TransactionTestCase
from django.contrib.auth.models import User
from . import models, views
from .templatetags import cooks_extras
from meals.models import mstr_recipe, meal_item
import uuid
from datetime import date, timedelta


class cook_views(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.tst_user = User.objects.create_user('view_test',
                                                 'views@mealcurator.com',
                                                 'johnpassword')
        self.other_user = User.objects.create_user('other_user',
                               'other@mealcurator.com',
                               'otherpassword')
        self.tst_plan = models.plan.objects.create(owner=self.tst_user,
                                                   name='Test Meal Plan')
        self.tst_recipe = mstr_recipe.objects.create(
                                        meal_id=uuid.uuid1(),
                                        title='Cook Test Recipe',
                                        rec_url="https://www.mealcurator.com",
                                        vegan=False,
                                        vegetarian=False,
                                        meal_time='bk',
                                        dish_type='sp',
                                        cooking_method='st',
                                        cooking_time='20',
                                        times_selected=0,
                                        sumreview=0,
                                        numreview=0,
                                        found_words="test"
        )
# TODO: Make test suite that adds above in order

        self.tst_recipe_add = mstr_recipe.objects.create(
                                        meal_id=uuid.uuid1(),
                                        title='Cook Test Recipe Add',
                                        rec_url="https://www.mealcurator.com",
                                        vegan=False,
                                        vegetarian=False,
                                        meal_time='bk',
                                        dish_type='sp',
                                        cooking_method='st',
                                        cooking_time='20',
                                        times_selected=0,
                                        sumreview=0,
                                        numreview=0,
                                        found_words="test"
        )
# TODO: Make test item
        self.tst_item = meal_item.objects.create(
                                item_name='testItem',
                                item_location='un'
        )
        self.tst_plan_meal = models.plan_meal.objects.create(
                                        meal=self.tst_recipe,
                                        plan=self.tst_plan,
        )
        self.factory = RequestFactory()

    def test_cook_profile(self):
        request = self.factory.get('/cooks/register/welcome')
        request.user = self.tst_user
        response = views.cook_profile(request)
        self.assertEqual(response.status_code, 200)

    def test_view_plans(self):
        request = self.factory.get('/cooks/viewplans')
        request.user = self.tst_user
        response = views.view_plans(request)
        self.assertEqual(response.status_code, 200)

    def test_account_management(self):
        request = self.factory.get('/cooks/account')
        request.user = self.tst_user
        response = views.account_management(request)
        self.assertEqual(response.status_code, 200)

    def test_account_delete_confirm(self):
        request = self.factory.get('/cooks/account/delete-confirm')
        request.user = self.tst_user
        response = views.account_delete_confirm(request)
        self.assertEqual(response.status_code, 200)

    def test_plan_create(self):
        self.assertEqual(self.tst_plan.__str__(), 'Test Meal Plan')

    def test_view_plan(self):
        request = self.factory.get('/cooks/viewplans')
        request.user = self.tst_user
        response = views.view_plan(request, self.tst_plan.pk,
                                   4, self.tst_recipe.meal_id)
        self.assertEqual(response.status_code, 200)

    def test_view_plan_list(self):
        request = self.factory.get('/cooks/list')
        request.user = self.tst_user
        response = views.view_plan(request, self.tst_plan.pk)
        self.assertEqual(response.status_code, 200)

    def test_view_plan_add(self):
        request = self.factory.get('/cooks/mod_plan', follow=True)
        request.user = self.tst_user
        response = views.add_meal_to_plan(request,
                                          self.tst_plan.pk,
                                          self.tst_recipe_add.meal_id)
        meals = models.plan_meal.objects.filter(plan=self.tst_plan.pk)
        # Check that above meal and default was added
        self.assertEqual(len(meals), 2)
        self.assertEqual(response.status_code, 302)

    def test_list_add(self):
        data = {'item-qty': 1,
                'item-qty-dec': '1/2',
                'item-uom': 'ea',
                'new-item': 'NewItem'}
        request = self.factory.post('/cooks/add_list', data=data)
        request.user = self.tst_user
        response = views.list_add(request,
                                  self.tst_plan.pk,
                                  meal_id=self.tst_recipe_add.meal_id)
        items = models.plan_list.objects.filter(owner=self.tst_user,
                                                plan=self.tst_plan.pk)
        # Check that above item was added to meal
        self.assertEqual(len(items), 1)
        self.assertEqual(response.status_code, 302)

    def test_val_ret_lstp(self):
        values = [('key', 'value'),
                  ('notkey', 'notvalue')]
        self.assertEqual(cooks_extras.val_ret_lstp(values, 'key'), 'value')

    def test_dec_cleaner(self):
        test_case = [(2.2, '2-1/5'),
                     (3, '3'),
                     (4.99, '5'),
                     (0.25, '1/4'),
                     ]
        for test in test_case:
            self.assertEqual(cooks_extras.dec_cleaner(test[0]), test[1])
        self.assertListEqual(cooks_extras.dec_cleaner(2.5, True), ['2', '1/2'])

    def test_cooks_extras_choice_finder(self):
        sections = cooks_extras.choice_finder('pr', 'sections')
        uom = cooks_extras.choice_finder('ts', 'uoms')
        change = cooks_extras.choice_finder('fx', 'change')

        self.assertEqual(sections, 'Produce')
        self.assertEqual(uom, 'Tsp')
        self.assertEqual(change, 'Fixed')

    def test_calendar_view(self):
        request = self.factory.get(f'/cooks/calendar/{self.tst_plan.pk}')
        request.user = self.tst_user
        response = views.meal_plan_calendar(request, self.tst_plan.pk)
        self.assertEqual(response.status_code, 200)

    def test_calendar_defaults_to_sunday_and_14_days(self):
        request = self.factory.get(f'/cooks/calendar/{self.tst_plan.pk}')
        request.user = self.tst_user

        start_date = views._calendar_start_date(self.tst_plan, request)
        expected_sunday = date.today() - timedelta(days=(date.today().weekday() + 1) % 7)

        self.assertEqual(start_date, expected_sunday)
        self.assertEqual(views._calendar_day_count(request), 14)

    def test_calendar_start_uses_earliest_recipe_if_earlier_than_current_week(self):
        current_sunday = date.today() - timedelta(days=(date.today().weekday() + 1) % 7)
        earlier_recipe_date = current_sunday - timedelta(days=3)
        models.plan_meal_calendar.objects.create(
            plan=self.tst_plan,
            plan_meal=self.tst_plan_meal,
            scheduled_date=earlier_recipe_date,
            section_preset='di',
            section_label='Dinner'
        )

        request = self.factory.get(f'/cooks/calendar/{self.tst_plan.pk}')
        request.user = self.tst_user

        start_date = views._calendar_start_date(self.tst_plan, request)
        expected_start = earlier_recipe_date - timedelta(days=(earlier_recipe_date.weekday() + 1) % 7)
        self.assertEqual(start_date, expected_start)

    def test_calendar_day_count_rounds_to_full_weeks(self):
        request = self.factory.get(f'/cooks/calendar/{self.tst_plan.pk}?days=8')
        request.user = self.tst_user
        self.assertEqual(views._calendar_day_count(request), 14)

    def test_calendar_add_move_delete(self):
        add_data = {
            'plan_meal_id': self.tst_plan_meal.id,
            'scheduled_date': date.today().isoformat(),
            'section_preset': 'di',
            'section_label': 'Dinner',
        }
        add_request = self.factory.post(f'/cooks/calendar/{self.tst_plan.pk}/add', data=add_data)
        add_request.user = self.tst_user
        add_response = views.calendar_add_meal(add_request, self.tst_plan.pk)
        self.assertEqual(add_response.status_code, 302)

        sched = models.plan_meal_calendar.objects.get(plan=self.tst_plan,
                      plan_meal=self.tst_plan_meal)

        move_request = self.factory.post(
            f'/cooks/calendar/{self.tst_plan.pk}/move/{sched.id}',
            data={'scheduled_date': (date.today().replace(day=min(28, date.today().day + 1))).isoformat()}
        )
        move_request.user = self.tst_user
        move_response = views.calendar_move_meal(move_request, self.tst_plan.pk, sched.id)
        self.assertEqual(move_response.status_code, 200)

        delete_request = self.factory.post(f'/cooks/calendar/{self.tst_plan.pk}/delete/{sched.id}', data={})
        delete_request.user = self.tst_user
        delete_response = views.calendar_delete_meal(delete_request, self.tst_plan.pk, sched.id)
        self.assertEqual(delete_response.status_code, 302)

        self.assertFalse(models.plan_meal_calendar.objects.filter(id=sched.id).exists())

    def test_calendar_note_add_update_delete(self):
        note_date = date.today().isoformat()

        first_add_request = self.factory.post(
            f'/cooks/calendar/{self.tst_plan.pk}/note/add',
            data={'scheduled_date': note_date,
                  'note_text': 'Use leftovers tonight'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        first_add_request.user = self.tst_user
        first_add_response = views.calendar_add_note(first_add_request, self.tst_plan.pk)
        self.assertEqual(first_add_response.status_code, 200)

        second_add_request = self.factory.post(
            f'/cooks/calendar/{self.tst_plan.pk}/note/add',
            data={'scheduled_date': note_date,
                  'note_text': 'Defrost chicken for tomorrow'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        second_add_request.user = self.tst_user
        second_add_response = views.calendar_add_note(second_add_request, self.tst_plan.pk)
        self.assertEqual(second_add_response.status_code, 200)

        notes = list(models.plan_calendar_placeholder.objects.filter(
            plan=self.tst_plan,
            placeholder_date=note_date
        ))
        self.assertEqual(len(notes), 2)

        note_to_edit = notes[0]
        update_request = self.factory.post(
            f'/cooks/calendar/{self.tst_plan.pk}/note/update/{note_to_edit.id}',
            data={'note_text': 'Switch to pasta leftovers'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        update_request.user = self.tst_user
        update_response = views.calendar_update_note(update_request,
                                                     self.tst_plan.pk,
                                                     note_to_edit.id)
        self.assertEqual(update_response.status_code, 200)
        note_to_edit.refresh_from_db()
        self.assertEqual(note_to_edit.label, 'Switch to pasta leftovers')

        note_to_delete = notes[1]
        delete_request = self.factory.post(
            f'/cooks/calendar/{self.tst_plan.pk}/note/delete/{note_to_delete.id}',
            data={},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        delete_request.user = self.tst_user
        delete_response = views.calendar_delete_note(delete_request,
                                                     self.tst_plan.pk,
                                                     note_to_delete.id)
        self.assertEqual(delete_response.status_code, 200)
        self.assertFalse(models.plan_calendar_placeholder.objects.filter(id=note_to_delete.id).exists())

    def test_calendar_notes_deleted_with_plan(self):
        models.plan_calendar_placeholder.objects.create(
            plan=self.tst_plan,
            placeholder_date=date.today(),
            label='Dinner at parents house'
        )
        models.plan_calendar_placeholder.objects.create(
            plan=self.tst_plan,
            placeholder_date=date.today(),
            label='Prep slow cooker in morning'
        )
        request = self.factory.get(f'/cooks/del_plan/{self.tst_plan.pk}')
        request.user = self.tst_user
        response = views.del_plan(request, self.tst_plan.pk)
        self.assertEqual(response.status_code, 302)

        self.assertFalse(models.plan_calendar_placeholder.objects.filter(plan=self.tst_plan).exists())
