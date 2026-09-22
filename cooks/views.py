from datetime import datetime, timedelta

from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.contrib.auth import logout
from django.contrib import messages
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.contrib.auth.models import User
from django.urls import reverse_lazy
from django.db.models import F, Sum, Max, Case, When, Value
from django.views.generic.edit import CreateView
from django.contrib.postgres.search import SearchQuery, SearchRank
from django.utils import timezone
from cooks.models import (plan, plan_meal, plan_list, plan_meal_calendar,
                          plan_calendar_placeholder)
from meals.models import meal_item, mstr_recipe, mstr_recipe_list
from mealcurator import choices
from mealcurator.helperfuncs import check_blank
from .forms import create_cook_form, account_update_form


def register_cook(request):
    form = create_cook_form
    if request.method == 'POST':
        form = create_cook_form(request.POST)
        if form.is_valid():
            form.save()
            return redirect('login')
    context = {'form': form}
    return render(request, 'registration/register.html', context=context)


@login_required
def cook_profile(request):
    user = request.user
    name = f'{user.first_name} {user.last_name}'
    email = user.email
    # TODO: Make a test to check for name
    welcome_id = 'Hello Mysterious...'
    if len(name) > 1:
        welcome_id = name
    if len(name) <= 1 and len(email) > 0:
        welcome_id = email
    if len(email) > 1 and len(name) > 1:
        welcome_id = f'{name} : {email}'
    meal_plans = (plan.objects
                      .filter(owner=request.user, soft_delete=False)
                      .prefetch_related('meals_on_plan__meal'))

    plan_cards = []
    for meal_plan in meal_plans:
        recipe_titles = []
        recipe_count = 0
        for plan_recipe in meal_plan.meals_on_plan.all():
            if plan_recipe.meal.dummy:
                continue
            recipe_count += 1
            if len(recipe_titles) < 3:
                recipe_titles.append(plan_recipe.meal.title)

        plan_cards.append({
            'id': meal_plan.id,
            'name': meal_plan.name,
            'description': meal_plan.description,
            'recipe_titles': recipe_titles,
            'recipe_count': recipe_count,
        })

    context = {'username': user.username,
               'welcome': welcome_id,
               'plans': meal_plans,
               'plan_cards': plan_cards,
               }
    return render(request, 'registration/welcome.html', context=context)


class make_plan(CreateView):
    login_required = True
    model = plan
    fields = ['name', 'description']
    success_url = reverse_lazy('welcome')
    template_name_suffix = '_make'

    def form_valid(self, form):
        cook = form.save(commit=False)
        cook.owner = User.objects.get(id=self.request.user.id)
        cook.save()
        dummy_plan = plan_meal.objects.create(
                        meal_id=mstr_recipe.objects.get(dummy=True).meal_id,
                        plan_id=cook.id)
        plan_list.objects.create(owner=cook.owner, plan_id=cook.id,
                                 meal_id=dummy_plan.meal_id, item_id=1)
        return redirect('welcome')


@login_required
def view_plans(request):
    meal_plans = plan.objects.filter(owner=request.user, soft_delete=False)
    context = {'meal_plans': meal_plans}
    template = 'cooks/plan.html'
    return render(request, template, context)


@login_required
def view_plan(request, plan_id, review=None, meal_id=None):
    meal_plans = plan.objects.get(owner=request.user, id=plan_id)
    meals = meal_plans.meals_on_plan.all().values('id', 'meal_id', 'meal__title',
                                                  'meal__vegan',
                                                  'meal__vegetarian',
                                                  'meal__meal_time',
                                                  'meal__cooking_time',
                                                  'meal__dish_type',
                                                  'meal__cooking_method',
                                                  'meal__protein_type',
                                                  'meal__rec_url',
                                                  'meal__dummy',
                                                  'review',)
    if review:
        cur_review = plan_meal.objects.get(meal_id=meal_id,
                                           plan_id=plan_id).review
        diff = review - cur_review
        numreview = 0
        if cur_review == 0:
            numreview = 1
        mstr_recipe.objects.filter(meal_id=meal_id).update(sumreview=F('sumreview') + diff,
                                                           numreview=F('numreview') + numreview)
        plan_meal.objects.filter(plan_id=plan_id,
                                 meal_id=meal_id).update(review=review)
    context = {'meals': meals,
               'plan_view': True,
               'mp': meal_plans,
               }
    if 'viewplans' in request.path_info:
        template = 'meals/showmeals.html'
    else:
        template = 'cooks/list.html'
    return render(request, template, context)


@login_required
def add_to_plan(request, plan_id):
    meal_plan = plan.objects.get(owner=request.user, id=plan_id)
    meals_on_plan = meal_plan.meals_on_plan.all()
    meals = mstr_recipe.objects.exclude(meal_id__in=meals_on_plan.values_list(
                                        'meal_id',
                                        flat=True)).defer('found_words')
    search = {}
    for value in ['meal_time', 'cooking_time', 'cooking_method', 'dish_type', 'protein_type', 'q']:
        try:
            val = request.GET[value]
            if val == '%':
                continue
            elif value == 'q':
                if val == '':
                    continue
                else:
                    query = SearchQuery(val)
            else:
                search[f'{value}__exact'] = val
        except:
            continue

    if len(search) > 0:
        meals = meals.filter(**search)
    if 'query' in locals():
        meals = meals.annotate(rank=SearchRank('mstr_search__search_vector',
                               query)).filter(mstr_search__search_vector=query).order_by('-rank')

    context = {'meals': meals,
               'add_to_plan_view': True,
               'mp': meal_plan,
               'meal_time': choices.meal_time_choices,
               'dish_type': choices.dish_type_choices,
               'cooking_method': choices.cooking_method_choices,
               'cooking_time': choices.cook_time_choices,
               'protein_choices': choices.protein_choices,
               'request': request,
               }
    template = 'meals/showmeals.html'
    return render(request, template, context)


@login_required
def add_meal_to_plan(request, plan_id, meal_id):
    mstr_recipe.objects.filter(meal_id=meal_id).update(times_selected=F('times_selected') + 1)
    plan_meal.objects.create(meal_id=meal_id, plan_id=plan_id)
    mstr_list = mstr_recipe_list.objects.filter(meal_id=meal_id)
    if len(mstr_list) > 0:
        objs = [plan_list(owner=request.user,
                          plan_id=plan_id,
                          meal_id=meal_id,
                          item_id=1)
                ]
        for itm in mstr_list:
            objs.append(plan_list(
                            owner=request.user,
                            plan_id=plan_id,
                            meal_id=meal_id,
                            item=itm.item,
                            qty=itm.qty,
                            uom=itm.uom,
                                )
                        )
        out = plan_list.objects.bulk_create(objs)
    else:
        plan_list.objects.create(owner=request.user, plan_id=plan_id,
                                 meal_id=meal_id, item_id=1)
    return redirect('add_to_plan', plan_id=plan_id)


@login_required
def del_meal_from_plan(request, plan_id, meal_id):
    plan_meal_calendar.objects.filter(plan_id=plan_id,
                                      plan_meal__meal_id=meal_id).delete()
    plan_meal.objects.filter(meal_id=meal_id, plan_id=plan_id).delete()
    plan_list.objects.filter(owner=request.user,
                             plan_id=plan_id, meal_id=meal_id).delete()
    mstr_recipe.objects.filter(meal_id=meal_id).update(times_selected=F('times_selected') - 1)
    return redirect('view-plan', plan_id=plan_id)


@login_required
def del_plan(request, plan_id):
    plan.objects.filter(id=plan_id,
                        owner=request.user).update(soft_delete=True)
    plan_list.objects.filter(owner=request.user, plan_id=plan_id).delete()
    plan_calendar_placeholder.objects.filter(plan_id=plan_id).delete()
    return redirect('welcome')


def _calendar_start_date(meal_plan, request):
    start_param = request.GET.get('start')
    if start_param:
        try:
            return datetime.strptime(start_param, '%Y-%m-%d').date()
        except ValueError:
            pass

    def sunday_on_or_before(target_date):
        days_since_sunday = (target_date.weekday() + 1) % 7
        return target_date - timedelta(days=days_since_sunday)

    earliest = (plan_meal_calendar.objects.filter(plan=meal_plan)
                .order_by('scheduled_date')
                .values_list('scheduled_date', flat=True)
                .first())
    today = timezone.localdate()
    base_sunday = sunday_on_or_before(today)
    if earliest and earliest < base_sunday:
        return sunday_on_or_before(earliest)
    return base_sunday


def _calendar_day_count(request):
    days = request.GET.get('days', '14')
    try:
        days = int(days)
    except ValueError:
        days = 14
    days = max(7, min(days, 56))
    return ((days + 6) // 7) * 7


def _calendar_payload(meal_plan, start_date, day_count):
    end_date = start_date + timedelta(days=day_count - 1)
    entries = (plan_meal_calendar.objects
               .filter(plan=meal_plan,
                       scheduled_date__gte=start_date,
                       scheduled_date__lte=end_date)
               .select_related('plan_meal__meal')
               .order_by('scheduled_date', 'date_created', 'id'))
    note_items = (plan_calendar_placeholder.objects
                  .filter(plan=meal_plan,
                          placeholder_date__gte=start_date,
                          placeholder_date__lte=end_date)
                  .order_by('placeholder_date', 'date_created', 'id'))

    entries_by_date = {}
    notes_by_date = {}
    for day_offset in range(day_count):
        cur_date = start_date + timedelta(days=day_offset)
        iso_day = cur_date.isoformat()
        entries_by_date[iso_day] = []
        notes_by_date[iso_day] = []

    for entry in entries:
        day_key = entry.scheduled_date.isoformat()
        entries_by_date.setdefault(day_key, []).append({
            'id': entry.id,
            'meal_id': str(entry.plan_meal.meal_id),
            'meal_title': entry.plan_meal.meal.title,
            'meal_url': entry.plan_meal.meal.rec_url,
            'review': entry.plan_meal.review if entry.plan_meal else 0,
            'section_preset': entry.section_preset,
            'section_label': entry.section_label,
            'display_section': entry.display_section(),
        })

    for item in note_items:
        day_key = item.placeholder_date.isoformat()
        notes_by_date.setdefault(day_key, []).append({
            'id': item.id,
            'note': item.label,
        })

    day_rows = []
    for day_offset in range(day_count):
        cur_date = start_date + timedelta(days=day_offset)
        iso_day = cur_date.isoformat()
        day_rows.append({
            'date': cur_date,
            'iso_date': iso_day,
            'entries': entries_by_date.get(iso_day, []),
            'notes': notes_by_date.get(iso_day, []),
        })

    return {
        'day_count': day_count,
        'start_date': start_date,
        'end_date': end_date,
        'calendar_days': day_rows,
        'month_context': f"{start_date.strftime('%b %Y')} - {end_date.strftime('%b %Y')}",
    }


def _is_json_request(request):
    return request.headers.get('x-requested-with') == 'XMLHttpRequest'


@login_required
def meal_plan_calendar(request, plan_id):
    meal_plan = get_object_or_404(plan, owner=request.user,
                                  soft_delete=False, id=plan_id)
    start_date = _calendar_start_date(meal_plan, request)
    day_count = _calendar_day_count(request)
    payload = _calendar_payload(meal_plan, start_date, day_count)
    plan_meals = (plan_meal.objects
                  .filter(plan=meal_plan)
                  .exclude(meal__dummy=True)
                  .select_related('meal')
                  .order_by('meal__title'))

    context = {
        'mp': meal_plan,
        'plan_meals': plan_meals,
        'section_presets': plan_meal_calendar.section_presets,
        **payload,
    }
    return render(request, 'cooks/calendar.html', context)


@login_required
def calendar_add_meal(request, plan_id):
    meal_plan = get_object_or_404(plan, owner=request.user,
                                  soft_delete=False, id=plan_id)
    if request.method != 'POST':
        return redirect('plan-calendar', plan_id=plan_id)

    plan_meal_id = request.POST.get('plan_meal_id')
    scheduled_date = request.POST.get('scheduled_date')
    section_preset = request.POST.get('section_preset') or None
    section_label = request.POST.get('section_label') or None

    selected_plan_meal = get_object_or_404(plan_meal, id=plan_meal_id, plan=meal_plan)
    schedule = plan_meal_calendar.objects.create(
        plan=meal_plan,
        plan_meal=selected_plan_meal,
        scheduled_date=scheduled_date,
        section_preset=section_preset,
        section_label=section_label,
    )

    if _is_json_request(request):
        return JsonResponse({'ok': True, 'schedule_id': schedule.id})
    return redirect(f"{reverse_lazy('plan-calendar', kwargs={'plan_id': plan_id})}?start={scheduled_date}&days=14")


@login_required
def calendar_move_meal(request, plan_id, schedule_id):
    meal_plan = get_object_or_404(plan, owner=request.user,
                                  soft_delete=False, id=plan_id)
    schedule = get_object_or_404(plan_meal_calendar, id=schedule_id,
                                 plan=meal_plan)
    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'POST required'}, status=405)

    new_date = request.POST.get('scheduled_date')
    if not new_date:
        return JsonResponse({'ok': False, 'error': 'scheduled_date required'}, status=400)
    schedule.scheduled_date = new_date
    schedule.save(update_fields=['scheduled_date', 'date_updated'])
    return JsonResponse({'ok': True})


@login_required
def calendar_delete_meal(request, plan_id, schedule_id):
    meal_plan = get_object_or_404(plan, owner=request.user,
                                  soft_delete=False, id=plan_id)
    schedule = get_object_or_404(plan_meal_calendar, id=schedule_id,
                                 plan=meal_plan)
    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'POST required'}, status=405)
    schedule.delete()

    if _is_json_request(request):
        return JsonResponse({'ok': True})
    return redirect('plan-calendar', plan_id=plan_id)


@login_required
def calendar_update_label(request, plan_id, schedule_id):
    meal_plan = get_object_or_404(plan, owner=request.user,
                                  soft_delete=False, id=plan_id)
    schedule = get_object_or_404(plan_meal_calendar, id=schedule_id,
                                 plan=meal_plan)
    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'POST required'}, status=405)

    schedule.section_preset = request.POST.get('section_preset') or None
    schedule.section_label = request.POST.get('section_label') or None
    schedule.save(update_fields=['section_preset', 'section_label', 'date_updated'])

    if _is_json_request(request):
        return JsonResponse({'ok': True, 'display_section': schedule.display_section()})
    return redirect('plan-calendar', plan_id=plan_id)


@login_required
def calendar_add_note(request, plan_id):
    meal_plan = get_object_or_404(plan, owner=request.user,
                                  soft_delete=False, id=plan_id)
    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'POST required'}, status=405)

    scheduled_date = request.POST.get('scheduled_date')
    note_text = (request.POST.get('note_text') or '').strip()
    if not scheduled_date:
        return JsonResponse({'ok': False, 'error': 'scheduled_date required'}, status=400)

    if not note_text:
        return JsonResponse({'ok': False, 'error': 'note_text required'}, status=400)

    try:
        note_date = datetime.strptime(scheduled_date, '%Y-%m-%d').date()
    except ValueError:
        return JsonResponse({'ok': False, 'error': 'Invalid scheduled_date format'}, status=400)

    if len(note_text) > 120:
        return JsonResponse({'ok': False, 'error': 'note_text too long'}, status=400)

    note_obj = plan_calendar_placeholder.objects.create(
        plan=meal_plan,
        placeholder_date=note_date,
        label=note_text,
    )
    return JsonResponse({'ok': True, 'note_id': note_obj.id, 'note': note_obj.label})


@login_required
def calendar_update_note(request, plan_id, note_id):
    meal_plan = get_object_or_404(plan, owner=request.user,
                                  soft_delete=False, id=plan_id)
    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'POST required'}, status=405)

    note_obj = get_object_or_404(plan_calendar_placeholder,
                                 id=note_id,
                                 plan=meal_plan)
    note_text = (request.POST.get('note_text') or '').strip()

    if len(note_text) > 120:
        return JsonResponse({'ok': False, 'error': 'note_text too long'}, status=400)

    note_obj.label = note_text
    note_obj.save(update_fields=['label'])
    return JsonResponse({'ok': True, 'note_id': note_obj.id, 'note': note_obj.label})


@login_required
def calendar_delete_note(request, plan_id, note_id):
    meal_plan = get_object_or_404(plan, owner=request.user,
                                  soft_delete=False, id=plan_id)
    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'POST required'}, status=405)

    note_obj = get_object_or_404(plan_calendar_placeholder,
                                 id=note_id,
                                 plan=meal_plan)
    note_obj.delete()
    return JsonResponse({'ok': True})


@login_required
def account_management(request):
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'update_profile':
            form = account_update_form(request.POST, instance=request.user)
            if form.is_valid():
                form.save()
                messages.success(request, 'Account details updated.')
                return redirect('account-management')
        elif action == 'delete_account':
            return redirect('account-delete-confirm')
    else:
        form = account_update_form(instance=request.user)

    context = {
        'form': form,
    }
    return render(request, 'registration/account_management.html', context)


@login_required
def account_delete_confirm(request):
    if request.method == 'POST':
        acknowledge_loss = request.POST.get('acknowledge_loss') == 'on'
        confirm_text = request.POST.get('confirm_text', '').strip().upper()

        if acknowledge_loss and confirm_text == 'DELETE':
            user = request.user
            logout(request)
            user.delete()
            messages.success(request, 'Your account and related data have been permanently deleted.')
            return redirect('index')

        messages.error(
            request,
            'Deletion not confirmed. Please acknowledge data loss and type DELETE to continue.'
        )

    return render(request, 'registration/account_delete_confirm.html')


@xframe_options_sameorigin
@login_required
def list_idx(request, plan_id, shp=0):
    if 'shp_list' in request.path_info:
        shp = 1
    if shp == 0:
        list = (plan_list.objects.values('id', 'item_id', 'item__item_name',
                                         'uom', 'qty', 'meal__meal_id',
                                         'meal__title',
                                         'plan_id')
                                 .filter(owner=request.user, plan_id=plan_id))
        template = 'cooks/listedit.html'
    else:
        template = 'cooks/listshop.html'
        list = (plan_list.objects.values('item_id', 'item__item_name', 'uom',
                                         'item__item_location', 'plan_id')
                         .filter(owner=request.user, plan_id=plan_id)
                         .annotate(total_qty=Sum('qty'),
                                   got=Max(Case(
                                           When(got=True, then=1),
                                           default=Value(0))
                                           )
                                   )
                         .order_by('item__item_location', 'item', 'uom')
                )
    items = meal_item.objects.all()
    context = {'list': list, 'uoms': choices.uoms, 'items_search': items}
    return render(request, template, context)


@login_required
def list_add(request, plan_id, meal_id=None, plan_itm_id=None):
    if request.method == 'POST':
        item_qty = int(check_blank(request.POST.get('item-qty'), 0))
        item_dec = request.POST.get('item-qty-dec')
        item_uom = request.POST.get('item-uom')

        # Dict to look up fraction to decimal
        qty_lu = {'1/8': 0.125,
                  '1/4': 0.25,
                  '1/3': 0.334,
                  '1/2': 0.5,
                  '2/3': 0.667,
                  '3/4': 0.75,
                  }
        if item_dec == '%':
            item_dec = 0
        else:
            item_dec = qty_lu[item_dec]
        item_qty += item_dec
        if plan_itm_id:
            (plan_list.objects.filter(id=plan_itm_id, owner=request.user)
                              .update(qty=item_qty, uom=item_uom)
             )
        elif meal_id:
            sent_item = request.POST.get('new-item').lower()
            try:
                item = meal_item.objects.get(item_name=sent_item)
            except meal_item.DoesNotExist:
                meal_item.objects.create(item_name=sent_item)
                item = meal_item.objects.get(item_name=sent_item)
            plan_list.objects.create(owner=request.user, plan_id=plan_id,
                                     meal_id=meal_id, item=item, qty=item_qty,
                                     uom=item_uom)
    return redirect('list-idx', plan_id=plan_id)


@login_required
def list_del(request, plan_id, id):
    plan_list.objects.filter(id=id, owner=request.user).delete()
    return redirect('list-idx', plan_id=plan_id)


@login_required
def shp_got(request, plan_id, item_id, direction):
    new_val = True
    if direction == 0:
        new_val = False
    plan_list.objects.filter(owner=request.user,
                             plan_id=plan_id,
                             item_id=item_id).update(got=new_val)

    return redirect('list-idx-shp', plan_id, 1)
