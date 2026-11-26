from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from . import views

urlpatterns = [
    # Authentication
    path('auth/register/', views.RegisterView.as_view(), name='register'),
    path('auth/login/', views.login_view, name='login'),
    path('auth/neon/login/', views.neon_login_view, name='neon-login'),
    path('auth/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    
    # Donor endpoints
    path('donor/profile/', views.DonorProfileView.as_view(), name='donor-profile'),
    path('donor/profile/update/', views.UpdateDonorProfileView.as_view(), name='donor-profile-update'),
    path('donor/dashboard/', views.DashboardStatsView.as_view(), name='donor-dashboard'),
    
    # Donation scheduling
    path('donations/schedule/', views.ScheduleDonationView.as_view(), name='schedule-donation'),
    path('donations/schedules/', views.ListSchedulesView.as_view(), name='list-schedules'),
    
    # Hospitals
    path('hospitals/', views.ListHospitalsView.as_view(), name='list-hospitals'),
    path('hospitals/<int:pk>/', views.HospitalDetailView.as_view(), name='hospital-detail'),
    
    # Leaderboard (NEW - Additive Feature)
    path('donors/leaderboard/', views.TopDonorsLeaderboardView.as_view(), name='donors-leaderboard'),
    
    # Admin endpoints
    path('admin/stats/', views.AdminStatsView.as_view(), name='admin-stats'),
    path('admin/donors/', views.AdminDonorsListView.as_view(), name='admin-donors'),
    path('admin/schedules/<int:pk>/done/', views.MarkScheduleDoneView.as_view(), name='mark-schedule-done'),
    path('admin/schedules/<int:pk>/cancel/', views.MarkScheduleCanceledView.as_view(), name='mark-schedule-cancel'),
    path('admin/records/<int:pk>/update-lives/', views.UpdateLivesSavedView.as_view(), name='update-lives-saved'),
    path('admin/hospitals/add/', views.AddHospitalView.as_view(), name='add-hospital'),
    path('admin/hospitals/<int:pk>/create-account/', views.CreateHospitalAccountView.as_view(), name='create-hospital-account'),

    # FEATURE 4: Blood Inventory
    path('admin/inventory/', views.admin_inventory, name='admin-inventory'),

    # FEATURE 6: Activity Log
    path('admin/activity/', views.admin_activity, name='admin-activity'),

    # FEATURE 8: Deactivate / Reactivate Donors
    path('admin/donors/<int:pk>/toggle/', views.admin_toggle_donor, name='admin-toggle-donor'),

    # FEATURE 9: Hospital Ranking
    path('admin/hospitals/ranking/', views.admin_hospital_ranking, name='admin-hospital-ranking'),

    # FEATURE 7: Analytics / Charts
    path('admin/analytics/', views.admin_analytics, name='admin-analytics'),
]

