from django.contrib import admin
from .models import Table, Category, MenuItem, Order, OrderItem, Bill, Feedback, User  # adjust as needed

admin.site.register(Table)
admin.site.register(Category)
admin.site.register(MenuItem)
admin.site.register(Order)
admin.site.register(OrderItem)
admin.site.register(Bill)
admin.site.register(Feedback)
admin.site.register(User)
