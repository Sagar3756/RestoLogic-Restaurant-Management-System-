from django.urls import path
from . import views



urlpatterns = [
    # ✅ HOME / ROLE SELECTION (FIXES 404)
    path('', views.home, name='home'),
    
    # Customer Table Screen
    path('customer/table/<int:table_id>/menu/', views.customer_table_menu, name='customer_table_menu'),
    path('customer/table/<int:table_id>/cart/', views.customer_cart_summary, name='customer_cart'),
    path('customer/table/<int:table_id>/place-order/',views.customer_place_order,name='customer_place_order'),
    path('customer/table/<int:table_id>/order/<int:order_id>/',views.customer_order_detail,name='customer_order_detail',),
    path('customer/table/<int:table_id>/status/', views.customer_order_status, name='customer_order_status'),
    path('customer/table/<int:table_id>/bill/', views.customer_request_bill, name='customer_request_bill'),
    path('customer/table/<int:table_id>/add-cart/<int:item_id>/',views.customer_add_cart,name='customer_add_cart'),
    path('customer/table/<int:table_id>/remove-cart/<int:item_id>/',views.customer_remove_cart,name='customer_remove_cart'),
    path('customer/table/<int:table_id>/bill/<int:order_id>/', views.customer_bill, name='customer_bill'),
    path('customer/table/<int:table_id>/feedback/<int:order_id>/',views.customer_feedback,name='customer_feedback'),
    path(
    'customer/table/<int:table_id>/order/<int:order_id>/razorpay-order/',
    views.create_razorpay_order,
    name='create_razorpay_order'
),
    path(
    'customer/table/<int:table_id>/order/<int:order_id>/razorpay-success/',
    views.razorpay_payment_success,
    name='razorpay_payment_success'
),


    # Kitchen KDS
    path("kitchen/login/", views.kitchen_login, name="kitchen_login"),
    path("kitchen/logout/", views.kitchen_logout, name="kitchen_logout"),
    path("kitchen/register/", views.kitchen_register, name="kitchen_register"),
    path("kitchen/dashboard/", views.kitchen_dashboard, name="kitchen_dashboard"),
    path(
        "kitchen/ticket/<int:bill_id>/",
        views.kitchen_ticket_detail,
        name="kitchen_ticket_detail",
    ),
    path(
    "kitchen/ticket/<int:bill_id>/status/",
    views.kitchen_update_ticket_status,
    name="kitchen_update_ticket_status",
    ),
    
    # Manager Dashboard
    path('manager/register/', views.manager_register, name='manager_register'),
    path('manager/login/', views.manager_login, name='manager_login'),
    path('manager/logout/', views.manager_logout, name='manager_logout'),
    path('manager/dashboard/', views.manager_dashboard, name='manager_dashboard'),
    path('manager/menu/', views.manager_menu_management, name='manager_menu'),
    path('manager/category/add/', views.manager_add_category, name='manager_add_category'),
    path('manager/orders/', views.manager_orders_billing, name='manager_orders'),
    path('manager/reports/', views.manager_reports, name='manager_reports'),
    path('manager/tables/', views.manager_tables_staff, name='manager_tables'),
    path(
    'manager/orders/<int:order_id>/',
    views.manager_order_detail,
    name='manager_order_detail'
),
    path(
    "manager/orders/<int:bill_id>/paid/",
    views.manager_mark_paid,
    name="manager_mark_paid",
),
    path("manager/tables/<int:table_id>/free/", views.free_table, name="free_table"),
]
