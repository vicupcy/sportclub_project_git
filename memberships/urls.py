from django.urls import path

from . import views

app_name = 'memberships'
urlpatterns = [
    path('', views.PlanListView.as_view(), name='plan_list'),
    path('plans/new/', views.PlanCreateView.as_view(), name='plan_create'),
    path('plans/<int:pk>/edit/', views.PlanUpdateView.as_view(), name='plan_update'),
    path('plans/<int:pk>/delete/', views.PlanDeleteView.as_view(), name='plan_delete'),
    path('plans/<int:pk>/buy/', views.PurchaseView.as_view(), name='buy'),
    path('my/', views.MyMembershipsView.as_view(), name='my'),
    path('all/', views.MembershipListView.as_view(), name='all'),
    path('<int:pk>/cancel/', views.MembershipCancelView.as_view(), name='cancel'),
]
