"""
3-SCREEN RMS VIEWS: Customer Table → Kitchen KDS → Manager Dashboard
Exactly matches your specification table.
"""

from datetime import timedelta
from decimal import Decimal
import json
from urllib import request
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Sum
from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST, require_http_methods
from matplotlib.table import table
import razorpay
from django.db.models import Sum
from django.db.models.functions import TruncDate, TruncWeek
from django.shortcuts import render
from datetime import datetime
from .models import Bill, OrderStatus, Table, Order, MenuItem, Category, OrderItem, User
from django.db.models import Q
from django.contrib.auth.hashers import make_password
from django.contrib.auth.decorators import user_passes_test
from django.contrib.admin.views.decorators import staff_member_required

# =====================================================
# SHARED: Session Cart Helper
# =====================================================
def _get_cart_session(request, table_id):
    cart_key = f'cart_table_{table_id}'
    cart = request.session.get(cart_key, {})
    return cart, cart_key


def home(request):
    """
    Role Selection Page: Customer/Kitchen/Manager buttons
    """
    return render(request, 'role_selection.html')

TAX_RATE = Decimal('0.18')

def _get_cart(request, table_id):
    cart_key = f'cart_table_{table_id}'
    return cart_key, request.session.get(cart_key, {})

def _cart_totals(cart):
    from .models import MenuItem
    total = Decimal('0.00')
    count = 0
    for item_id_str, qty in cart.items():
        item = MenuItem.objects.get(id=int(item_id_str))
        qty = int(qty)
        total += item.price * qty
        count += qty
    return total, count
# =====================================================
# SCREEN 1: CUSTOMER TABLE SCREEN (No login, QR/table access)
# =====================================================

def customer_table_menu(request, table_id):
    table = get_object_or_404(Table, id=table_id)
    categories = Category.objects.all()
    menu_items = MenuItem.objects.all()

    cart_key, cart = _get_cart(request, table_id)
    total, count = _cart_totals(cart)

    return render(request, 'customer/table_menu.html', {
        'table': table,
        'categories': categories,
        'menu_items': menu_items,
        'cart_total': total,
        'cart_count': count,
        'search_query': request.GET.get('q', ''),
    })


@require_POST
def customer_add_cart(request, table_id, item_id):
    table = get_object_or_404(Table, id=table_id)
    item = get_object_or_404(MenuItem, id=item_id)

    cart_key, cart = _get_cart(request, table_id)
    cart[str(item_id)] = cart.get(str(item_id), 0) + 1
    request.session[cart_key] = cart
    request.session.modified = True

    total, count = _cart_totals(cart)
    return JsonResponse({'count': count, 'total': float(total)})

@require_POST
def customer_remove_cart(request, table_id, item_id):
    table = get_object_or_404(Table, id=table_id)

    cart_key, cart = _get_cart(request, table_id)
    key = str(item_id)
    if key in cart:
        cart[key] -= 1
        if cart[key] <= 0:
            del cart[key]
        request.session[cart_key] = cart
        request.session.modified = True

    total, count = _cart_totals(cart)
    return JsonResponse({'count': count, 'total': float(total)})


def customer_cart_summary(request, table_id):
    """
    Cart Summary Modal/Popup: Bottom bar → full cart view
    """
    table = get_object_or_404(Table, pk=table_id)
    cart, _ = _get_cart_session(request, table_id)
    
    cart_lines = []
    total = Decimal('0')
    for item_id_str, qty in cart.items():
        item = get_object_or_404(MenuItem, pk=item_id_str)
        subtotal = item.price * qty
        cart_lines.append({'item': item, 'qty': qty, 'subtotal': subtotal})
        total += subtotal
    
    return render(request, 'customer/cart_modal.html', {
        'table': table, 'cart_lines': cart_lines, 'total': total
    })

TAX_RATE = Decimal('0.10')  # 5% example


def customer_place_order(request, table_id):
    table = get_object_or_404(Table, id=table_id)
    cart_key = f'cart_table_{table_id}'
    cart = request.session.get(cart_key, {})

    # ---------- PLACE ORDER (POST) ----------
    if request.method == 'POST' and cart:
        subtotal = Decimal('0.00')
        cart_lines = []

        
    
        for item_id_str, qty in cart.items():
            item = get_object_or_404(MenuItem, id=int(item_id_str))
            qty = int(qty)
            line_total = item.price * qty
            subtotal += line_total
            cart_lines.append({'item': item, 'qty': qty, 'subtotal': line_total})

        tax_amount = subtotal * TAX_RATE
        total = subtotal + tax_amount

        order = Order.objects.create(
            table=table,
            subtotal=subtotal,
            tax_amount=tax_amount,
            total_amount=total,
        )


        for line in cart_lines:
            OrderItem.objects.create(
                order=order,
                menu_item=line['item'],          # field name in model
                quantity=line['qty'],
                price=line['item'].price,
                total=line['subtotal'],          # field name in model
            )


        bill = Bill.objects.create(
            order=order,
            subtotal=subtotal,
            tax_amount=tax_amount,
            service_charge=0,     # or whatever logic you have
            total=total,
        )

        # 🔴 NEW: mark table as occupied
        table.status = 'occupied'
        table.save()

        # clear cart
        request.session[cart_key] = {}
        request.session.modified = True

        # redirect so page reloads with empty cart but with order/bill visible
        return redirect('customer_place_order', table_id=table.id)

    # ---------- NORMAL GET ----------
    cart_lines = []
    total = Decimal('0.00')
    for item_id_str, qty in cart.items():
        item = get_object_or_404(MenuItem, id=int(item_id_str))
        qty = int(qty)
        subtotal = item.price * qty
        total += subtotal
        cart_lines.append({'item': item, 'qty': qty, 'subtotal': subtotal})

    # last order for this table (may be None)
    order = Order.objects.filter(table=table).order_by('-created_at').first()
    bill = Bill.objects.filter(order=order).first() if order else None

    return render(request, 'customer/cart_modal.html', {
        'table': table,
        'cart_lines': cart_lines,
        'total': total,
        'order': order,
        'bill': bill,
    })
    
def customer_order_status(request, table_id):
    """
    Live Status Pills: new→preparing→ready (polling/AJAX)
    """
    table = get_object_or_404(Table, pk=table_id)
    latest_order = Order.objects.filter(table=table).order_by('-created_at').first()
    
    if latest_order:
        return JsonResponse({
            'status': latest_order.status,
            'status_text': dict(Order.STATUS_CHOICES).get(latest_order.status, ''),
            'updated': latest_order.created_at.isoformat()
        })
    return JsonResponse({'status': 'no_order'})

 

def order_status_view(request, table_id, order_id):
    table = Table.objects.get(id=table_id)
    order = Order.objects.get(id=order_id, table=table)
    items = order.items.all()  # Assuming related_name='items'
    eta = order.created_at + timedelta(minutes=order.estimated_minutes)
    context = {
        'order': order,
        'table': table,
        'items': items,
        'eta': eta,
    }
    return render(request, 'customer/order_status.html', context)  # Your template name


@require_http_methods(["POST"])
def customer_request_bill(request, table_id):
    """Bill Request Button → Notify manager"""
    table = get_object_or_404(Table, pk=table_id)
    latest_order = Order.objects.filter(table=table).order_by('-created_at').first()
    
    if latest_order:
        latest_order.status = 'ready'  # Triggers billing flow
        latest_order.save()
    
    return JsonResponse({'success': True, 'message': 'Bill requested!'})

@require_http_methods(["GET", "POST"])
def customer_feedback(request, table_id, order_id):
    order = Order.objects.get(id=order_id)
    table = Table.objects.get(id=table_id)

    if request.method == "POST":
        # save feedback here...
        # Feedback.objects.create(...)

        messages.success(
            request,
            "Thank you for sharing your feedback! You make us better every visit."
        )
        return redirect('customer_order_detail', table_id=table.id, order_id=order.id)

    return render(request, 'customer/feedback.html', {
        'order': order,
        'table': table,
    })

def customer_bill(request, table_id, order_id):
    order = get_object_or_404(Order, id=order_id, table_id=table_id)

    bill, created = Bill.objects.get_or_create(
        order=order,
        defaults={
            'subtotal': order.subtotal,
            'tax_amount': order.tax_amount,
            'service_charge': 0,  # or your logic
            'total': order.total_amount,  # or order.subtotal + order.tax_amount
        }
    )

    if request.method == 'POST' and request.POST.get('mark_paid'):
        bill.is_paid = True
        bill.save()
        return redirect('customer_bill', table_id=table_id, order_id=order_id)

    return render(request, 'customer/bill.html', {'order': order, 'bill': bill})

    
def customer_order_detail(request, table_id, order_id):
    order = Order.objects.get(id=order_id, table_id=table_id)
    table = order.table  # or Table.objects.get(id=table_id)

    return render(request, 'customer/order_detail.html', {
        'order': order,
        'table': table,
    })

# =====================================================
# SCREEN 2: KITCHEN SCREEN (KDS - Live Orders)
# =====================================================

def kitchen_login(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        user = authenticate(request, username=username, password=password)
        if user is None:
            messages.error(request, "Invalid username or password.")
        else:
            # Allow only kitchen-related roles here
            if user.role in ["waiter", "cook", "assistant_chef", "cleaning_staff", "manager"]:
                login(request, user)
                return redirect("kitchen_dashboard")
            else:
                messages.error(request, "You do not have access to the kitchen panel.")
    return render(request, "kitchen/login.html")


@login_required
def kitchen_logout(request):
    logout(request)
    return redirect("kitchen_login")

def is_manager(user):
    return user.is_authenticated and user.role == "manager"


def kitchen_register(request):
    """
    Manager-only: create kitchen users with roles
    (waiter, cook, assistant_chef, cleaning_staff).
    """
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")
        full_name = request.POST.get("full_name")
        role = request.POST.get("role")

        if not username or not password or not role:
            messages.error(request, "Username, password and role are required.")
        elif User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists.")
        else:
            user = User(
                username=username,
                password=make_password(password),
                role=role,
                first_name=full_name or "",
            )
            user.save()
            messages.success(request, f"{role.replace('_', ' ').title()} created successfully.")
            return redirect("kitchen_register")

    return render(request, "kitchen/register.html")

@login_required
def kitchen_dashboard(request):
    """
    Very basic dashboard: later we will show live tickets here.
    """
    # Example: get today’s paid bills as "tickets"
    from django.utils import timezone
    from django.db.models import Count

    today = timezone.now().date()
    tickets = (
        Bill.objects.filter(created_at__date=today, is_paid=True)
        .select_related("order__table")
        .order_by("-created_at")[:20]
    )

    total_tickets = tickets.count()
    context = {
        "tickets": tickets,
        "total_tickets": total_tickets,
        "today": today,
    }
    return render(request, "kitchen/dashboard.html", context)

@login_required(login_url='/kitchen/')
def kitchen_live_orders(request):
    """
    Live Orders Table: /kitchen/live-orders/
    - Color-coded rows (new=orange, preparing=yellow, ready=green)
    - Auto-refresh every 10s
    """
    orders = Order.objects.filter(
        status__in=['new', 'preparing']
    ).select_related('table').prefetch_related('items__item').order_by('-created_at')
    return render(request, 'kitchen/live_orders.html', {'orders': orders})

@login_required
def kitchen_completed_orders(request):
    """Completed Orders History"""
    orders = Order.objects.filter(
        status__in=['ready', 'served']
    ).order_by('-created_at')[:50]
    return render(request, 'kitchen/completed.html', {'orders': orders})

@require_http_methods(["POST"])
@login_required
@login_required
@require_POST
def kitchen_update_ticket_status(request, bill_id):
    bill = get_object_or_404(Bill.objects.select_related("order"), id=bill_id)
    new_status = request.POST.get("status")

    allowed_statuses = ["pending", "in_progress", "ready", "served", "cancelled"]
    if new_status in allowed_statuses:
        bill.order.status = new_status
        bill.order.save()

    return redirect("kitchen_ticket_detail", bill_id=bill_id)

@login_required
def kitchen_ticket_detail(request, bill_id):
    bill = get_object_or_404(
        Bill.objects.select_related("order__table"),
        id=bill_id,
    )
    # change OrderItem to your item model; filter by bill.order or bill
    items = (
        OrderItem.objects
        .filter(order=bill.order)
        .select_related("menu_item")
        .order_by("id")
    )

    context = {
        "bill": bill,
        "items": items,
    }
    return render(request, "kitchen/ticket_detail.html", context)
# =====================================================
# SCREEN 3: MANAGER DASHBOARD (Full Control)
# =====================================================

def manager_register(request):
    """
    Register a new manager account.
    """
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        confirm = request.POST.get('confirm')
        email = request.POST.get('email')

        if password != confirm:
            messages.error(request, 'Passwords do not match.')
            return redirect('manager_register')

        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username already taken.')
            return redirect('manager_register')

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            role='manager'
        )
        messages.success(request, 'Manager registered successfully. Please login.')
        return redirect('manager_login')

    return render(request, 'manager/register.html')


def manager_login(request):
    """
    Login for manager, redirects to manager dashboard.
    """
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')

        user = authenticate(request, username=username, password=password)
        if user is not None and getattr(user, 'role', '') == 'manager':
            login(request, user)
            return redirect('manager_dashboard')
        messages.error(request, 'Invalid credentials or not a manager.')
        return redirect('manager_login')

    return render(request, 'manager/login.html')

def manager_logout(request):
    logout(request)
    return redirect('manager_login')

@login_required
def manager_dashboard(request):
    today = timezone.now().date()

    tables = Table.objects.all()
    orders_today = Order.objects.filter(created_at__date=today)

    # Live / pending orders (adjust statuses to your choices)
    live_orders = orders_today.exclude(status='completed')
    pending_orders = orders_today.filter(status='pending')

    # Use status field on Table instead of is_occupied
    # Example: 'occupied' vs 'free' (change to match your choices)
    active_tables = tables.filter(status='occupied').count()

    today_sales = orders_today.aggregate(total=Sum('total_amount'))['total'] or 0

    context = {
        'tables': tables,
        'active_tables': active_tables,
        'today_sales': today_sales,
        'live_orders': live_orders,
        'pending_orders': pending_orders,
    }
    return render(request, 'manager/dashboard.html', context)

@login_required
def manager_menu_management(request):
    items = MenuItem.objects.select_related('category').order_by('category__name', 'name')

    categories = Category.objects.all()

    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        price = request.POST.get('price')
        category_id = request.POST.get('category')
        image = request.FILES.get('image')

        if name and price and category_id:
            category = get_object_or_404(Category, id=category_id)
            MenuItem.objects.create(
                name=name,
                price=price,
                category=category,
                image=image
            )
        # After saving, redirect to avoid resubmission and reload list
        return redirect('manager_menu')

    return render(request, 'manager/menu.html', {
        'items': items,
        'categories': categories,
    })


def manager_orders_billing(request):
    """All Orders + Generate Bills + Payment Status"""
    orders = Order.objects.select_related('table').prefetch_related('items').order_by('-created_at')
    
    orders_with_details = []
    for order in orders:
        bill = Bill.objects.filter(order=order).first()
        items_count = order.items.count()
        
        orders_with_details.append({
            'order': order,
            'bill': bill,
            'is_paid': bill.is_paid if bill else False,
            'items_count': items_count,
            'payment_status': 'Paid' if (bill and bill.is_paid) else 'Pending',
        })
    
    return render(request, 'manager/orders.html', {
        'orders_with_details': orders_with_details,
    })

def manager_order_detail(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    order_items = OrderItem.objects.filter(order=order)
    bill = Bill.objects.filter(order=order).first()

    return render(request, 'manager/order_detail.html', {
        'order': order,
        'order_items': order_items,
        'bill': bill,
    })


def manager_reports(request):
    start = request.GET.get('start')
    end = request.GET.get('end')

    if start and end:
        start_date = datetime.strptime(start, "%Y-%m-%d").date()
        end_date = datetime.strptime(end, "%Y-%m-%d").date()
    else:
        today = datetime.today().date()
        start_date = today.replace(day=1)
        end_date = today

    # Use Bill, not Order, and correct fields
    qs = Bill.objects.filter(
        created_at__date__gte=start_date,
        created_at__date__lte=end_date,
        is_paid=True,
    )

    daily = (
        qs.annotate(day=TruncDate('created_at'))
          .values('day')
          .annotate(total=Sum('total'))          # <-- was total_amount
          .order_by('day')
    )

    weekly = (
        qs.annotate(week=TruncWeek('created_at'))
          .values('week')
          .annotate(total=Sum('total'))          # <-- was total_amount
          .order_by('week')
    )

    daily_labels = [d['day'].strftime("%d %b") for d in daily]
    daily_totals = [float(d['total']) for d in daily]
    weekly_labels = [w['week'].strftime("Week of %d %b") for w in weekly]
    weekly_totals = [float(w['total']) for w in weekly]
    total_amount = sum(daily_totals)

    context = {
        "start": start_date,
        "end": end_date,
        "daily_labels": daily_labels,
        "daily_totals": daily_totals,
        "weekly_labels": weekly_labels,
        "weekly_totals": weekly_totals,
        "total_amount": total_amount,
    }
    return render(request, "manager/reports.html", context)

@login_required
def manager_tables_staff(request):
    # adjust these values to match your choices in Table.status
    available_tables = Table.objects.filter(status="available").order_by("number")
    occupied_tables = Table.objects.exclude(status="available").order_by("number")

    kitchen_staff = User.objects.filter(
        role__in=["waiter", "cook", "assistant_chef", "cleaning_staff"]
    ).order_by("role", "first_name", "username")

    context = {
        "available_tables": available_tables,
        "occupied_tables": occupied_tables,
        "kitchen_staff": kitchen_staff,
    }
    return render(request, "manager/tables_staff.html", context)

def manager_tables(request):
    tables = Table.objects.all().order_by("number")
    available_tables = tables.filter(status="available")
    occupied_tables = tables.exclude(status="available")  # occupied + cleaning

    kitchen_staff_qs = User.objects.filter(role="kitchen")

    return render(request, "manager/tables.html", {
        "available_tables": available_tables,
        "occupied_tables": occupied_tables,
        "kitchen_staff": kitchen_staff_qs,
    })


@require_POST
def free_table(request, table_id):
    table = get_object_or_404(Table, id=table_id)
    table.status = "available"
    table.save()
    return redirect("manager_tables")  # must be the tables page name


@login_required
def manager_add_category(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        if name:
            Category.objects.get_or_create(name=name)
        return redirect('manager_menu')  # your existing menu view name

    return render(request, 'manager/add_category.html')

@login_required
@require_POST
def manager_mark_paid(request, bill_id):
    bill = get_object_or_404(Bill.objects.select_related("order"), id=bill_id)

    # mark bill as paid
    bill.is_paid = True
    bill.save()

    # DO NOT force served here
    # keep existing status (pending / in_progress / ready / served)
    # kitchen staff will change it

    return redirect("manager_order_detail", bill.order.id)


@require_POST
def create_razorpay_order(request, table_id, order_id):
    bill = get_object_or_404(Bill, order__id=order_id, order__table_id=table_id)

    client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))

    amount_paise = int(bill.total * 100)  # Razorpay uses paise

    razorpay_order = client.order.create({
        "amount": amount_paise,
        "currency": "INR",
        "receipt": f"table-{table_id}-order-{order_id}",
        "payment_capture": 1,  # auto capture
    })

    return JsonResponse({
        "razorpay_key": settings.RAZORPAY_KEY_ID,
        "order_id": razorpay_order["id"],
        "amount": amount_paise,
        "currency": "INR",
    })


@require_POST
def razorpay_payment_success(request, table_id, order_id):
    bill = get_object_or_404(Bill, order__id=order_id, order__table_id=table_id)

    # Optional: verify signature with razorpay if you send all params
    # payment_id = request.POST.get("razorpay_payment_id")

    bill.is_paid = True
    bill.save()

    order = bill.order
    order.paid = True          # or order.status = 'paid'
    order.save()

    return redirect('customer_bill', table_id=table_id, order_id=order_id)
