import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import Navbar from '../components/Navbar';
import { useAuth } from '../context/AuthContext';
import { donationAPI, adminAPI, hospitalAPI } from '../services/api';
import './AdminDashboard.css';

const AdminDashboard = () => {
  const { isAdmin } = useAuth();
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState('overview');
  const [stats, setStats] = useState(null);
  const [schedules, setSchedules] = useState([]);
  const [hospitals, setHospitals] = useState([]);
  const [donors, setDonors] = useState([]);
  const [inventory, setInventory] = useState([]);
  const [activity, setActivity] = useState([]);
  const [ranking, setRanking] = useState([]);
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  
  // Hospital form
  const [showAddHospital, setShowAddHospital] = useState(false);
  const [newHospital, setNewHospital] = useState({ name: '', location: '' });
  
  // Modal states
  const [selectedSchedule, setSelectedSchedule] = useState(null);
  const [showMarkDoneModal, setShowMarkDoneModal] = useState(false);
  const [markDoneData, setMarkDoneData] = useState({
    hospital_id: '',
    blood_amount: 1.0,
  });
  const [showUpdateLivesModal, setShowUpdateLivesModal] = useState(false);
  const [updateLivesData, setUpdateLivesData] = useState({ lives_saved: 1 });

  // Hospital account form
  const [accountForm, setAccountForm] = useState({ hospitalId: null, username: '', password: '', email: '' });

  // FEATURE 4: Blood inventory form
  const [showSetStock, setShowSetStock] = useState(false);
  const [stockForm, setStockForm] = useState({ hospital_id: '', blood_type: 'A+', units_available: 1 });
  const BLOOD_TYPES = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-', 'unknown'];
  const bloodTypeLabel = (type) => (type === 'unknown' ? 'Yet Not Know' : (type || 'N/A'));

  useEffect(() => {
    if (!isAdmin) {
      navigate('/');
      return;
    }
    fetchData();
  }, [isAdmin, navigate]);

  const fetchData = async () => {
    try {
      const [statsRes, schedulesRes, hospitalsRes, donorsRes, inventoryRes,
             activityRes, rankingRes, analyticsRes] = await Promise.all([
        adminAPI.getStats(),
        donationAPI.getSchedules(),
        hospitalAPI.getAll(),
        adminAPI.getDonors(),
        adminAPI.getInventory(),
        adminAPI.getActivity(),
        adminAPI.getHospitalRanking(),
        adminAPI.getAnalytics(),
      ]);
      setStats(statsRes.data);
      setSchedules(schedulesRes.data.results || schedulesRes.data);
      setHospitals(hospitalsRes.data.results || hospitalsRes.data);
      setDonors(donorsRes.data.results || donorsRes.data);
      setInventory(inventoryRes.data.inventory || []);
      setActivity(activityRes.data.activity || []);
      setRanking(rankingRes.data.ranking || []);
      setAnalytics(analyticsRes.data);
    } catch (err) {
      console.error(err);
      setError('Failed to load data');
    } finally {
      setLoading(false);
    }
  };

  const handleMarkDone = async () => {
    try {
      await adminAPI.markScheduleDone(selectedSchedule.id, markDoneData);
      setSuccess('Donation marked as completed!');
      setShowMarkDoneModal(false);
      setSelectedSchedule(null);
      setMarkDoneData({ hospital_id: '', blood_amount: 1.0 });
      fetchData();
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to mark as done');
    }
  };

  const handleCancel = async (scheduleId) => {
    if (!window.confirm('Are you sure you want to cancel this schedule?')) {
      return;
    }
    try {
      await adminAPI.markScheduleCanceled(scheduleId);
      setSuccess('Schedule canceled successfully!');
      fetchData();
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to cancel schedule');
    }
  };

  const handleAddHospital = async (e) => {
    e.preventDefault();
    try {
      await adminAPI.addHospital(newHospital);
      setSuccess('Hospital added successfully!');
      setNewHospital({ name: '', location: '' });
      setShowAddHospital(false);
      fetchData();
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to add hospital');
    }
  };

  const handleCreateHospitalAccount = async (e) => {
    e.preventDefault();
    try {
      await adminAPI.createHospitalAccount(accountForm.hospitalId, {
        username: accountForm.username,
        password: accountForm.password,
        email: accountForm.email,
      });
      setSuccess('Hospital account created!');
      setAccountForm({ hospitalId: null, username: '', password: '', email: '' });
      fetchData();
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to create hospital account');
    }
  };

  const handleUpdateLivesSaved = async () => {
    try {
      await adminAPI.updateLivesSaved(selectedSchedule.record.id, updateLivesData);
      setSuccess('Lives saved updated successfully!');
      setShowUpdateLivesModal(false);
      setSelectedSchedule(null);
      fetchData();
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to update lives saved');
    }
  };

  // FEATURE 4: Set blood stock
  const handleSetStock = async (e) => {
    e.preventDefault();
    try {
      await adminAPI.setInventory({
        hospital_id: stockForm.hospital_id,
        blood_type: stockForm.blood_type,
        units_available: stockForm.units_available,
      });
      setSuccess('Blood stock saved successfully!');
      setShowSetStock(false);
      setStockForm({ hospital_id: '', blood_type: 'A+', units_available: 1 });
      fetchData();
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to save stock');
    }
  };

  // FEATURE 8: Toggle donor active status
  const handleToggleDonor = async (donor) => {
    const action = donor.is_active ? 'deactivate' : 'reactivate';
    if (!window.confirm(`Are you sure you want to ${action} ${donor.user?.username}?`)) {
      return;
    }
    try {
      const res = await adminAPI.toggleDonor(donor.id);
      setSuccess(res.data.is_active ? 'Donor reactivated!' : 'Donor deactivated!');
      fetchData();
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to update donor');
    }
  };

  const formatDate = (dateString) => {
    const date = new Date(dateString);
    return date.toLocaleString();
  };

  const getStatusBadge = (status) => {
    const colors = {
      done: { bg: '#d4edda', text: '#155724' },
      pending: { bg: '#fff3cd', text: '#856404' },
      canceled: { bg: '#f8d7da', text: '#721c24' },
    };
    const style = colors[status] || colors.pending;
    return (
      <span className="status-badge" style={{ backgroundColor: style.bg, color: style.text }}>
        {status.toUpperCase()}
      </span>
    );
  };

  const pendingSchedules = schedules.filter((s) => s.status === 'pending');
  const doneSchedules = schedules.filter((s) => s.status === 'done');
  const canceledSchedules = schedules.filter((s) => s.status === 'canceled');

  if (loading) {
    return (
      <div>
        <Navbar />
        <div className="admin-container">
          <div className="loading">Loading admin dashboard...</div>
        </div>
      </div>
    );
  }

  return (
    <div>
      <Navbar />
      <div className="admin-container">
        <div className="admin-header">
          <h1>Admin Dashboard</h1>
          <p>Manage donations, hospitals, and donors</p>
        </div>

        {error && (
          <div className="alert alert-error" onClick={() => setError('')}>
            {error} <span className="dismiss">(click to dismiss)</span>
          </div>
        )}
        {success && (
          <div className="alert alert-success" onClick={() => setSuccess('')}>
            {success} <span className="dismiss">(click to dismiss)</span>
          </div>
        )}

        {/* Tabs */}
        <div className="admin-tabs">
          <button
            className={`tab-btn ${activeTab === 'overview' ? 'active' : ''}`}
            onClick={() => setActiveTab('overview')}
          >
            Overview
          </button>
          <button
            className={`tab-btn ${activeTab === 'schedules' ? 'active' : ''}`}
            onClick={() => setActiveTab('schedules')}
          >
            Schedules
          </button>
          <button
            className={`tab-btn ${activeTab === 'hospitals' ? 'active' : ''}`}
            onClick={() => setActiveTab('hospitals')}
          >
            Hospitals
          </button>
          <button
            className={`tab-btn ${activeTab === 'donors' ? 'active' : ''}`}
            onClick={() => setActiveTab('donors')}
          >
            Donors
          </button>
          <button
            className={`tab-btn ${activeTab === 'inventory' ? 'active' : ''}`}
            onClick={() => setActiveTab('inventory')}
          >
            Blood Stock
          </button>
          <button
            className={`tab-btn ${activeTab === 'ranking' ? 'active' : ''}`}
            onClick={() => setActiveTab('ranking')}
          >
            Ranking
          </button>
          <button
            className={`tab-btn ${activeTab === 'analytics' ? 'active' : ''}`}
            onClick={() => setActiveTab('analytics')}
          >
            Analytics
          </button>
          <button
            className={`tab-btn ${activeTab === 'activity' ? 'active' : ''}`}
            onClick={() => setActiveTab('activity')}
          >
            Activity
          </button>
        </div>

        {/* Overview Tab */}
        {activeTab === 'overview' && (
          <div className="tab-content">
            <div className="stats-grid">
              <div className="stat-card">
                <div className="stat-icon">👥</div>
                <div className="stat-info">
                  <h3>{stats?.total_donors || 0}</h3>
                  <p>Total Donors</p>
                </div>
              </div>
              <div className="stat-card">
                <div className="stat-icon">🏥</div>
                <div className="stat-info">
                  <h3>{stats?.total_hospitals || 0}</h3>
                  <p>Hospitals</p>
                </div>
              </div>
              <div className="stat-card">
                <div className="stat-icon">🩸</div>
                <div className="stat-info">
                  <h3>{stats?.total_donations || 0}</h3>
                  <p>Total Donations</p>
                </div>
              </div>
              <div className="stat-card">
                <div className="stat-icon">📅</div>
                <div className="stat-info">
                  <h3>{stats?.pending_schedules || 0}</h3>
                  <p>Pending</p>
                </div>
              </div>
              <div className="stat-card">
                <div className="stat-icon">❤️</div>
                <div className="stat-info">
                  <h3>{stats?.total_lives_saved || 0}</h3>
                  <p>Lives Saved</p>
                </div>
              </div>
              <div className="stat-card">
                <div className="stat-icon">💉</div>
                <div className="stat-info">
                  <h3>{stats?.total_blood_units?.toFixed(1) || 0}</h3>
                  <p>Blood Units</p>
                </div>
              </div>
            </div>

            <div className="quick-section">
              <h2>Recent Pending Schedules</h2>
              {pendingSchedules.length === 0 ? (
                <p className="no-data">No pending schedules</p>
              ) : (
                <div className="schedules-list">
                  {pendingSchedules.slice(0, 5).map((schedule) => (
                    <div key={schedule.id} className="schedule-card">
                      <div className="schedule-info">
                        <strong>{schedule.donor?.user?.first_name} {schedule.donor?.user?.last_name}</strong>
                        <span>{formatDate(schedule.scheduled_date)}</span>
                        <span className="type-badge">
                          {schedule.donation_type === 'station' ? '🏢 Station' : '🏠 Home'}
                        </span>
                      </div>
                      <div className="schedule-actions">
                        <button
                          className="btn-success btn-sm"
                          onClick={() => {
                            setSelectedSchedule(schedule);
                            setShowMarkDoneModal(true);
                          }}
                        >
                          ✓ Done
                        </button>
                        <button
                          className="btn-danger btn-sm"
                          onClick={() => handleCancel(schedule.id)}
                        >
                          ✗ Cancel
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* Schedules Tab */}
        {activeTab === 'schedules' && (
          <div className="tab-content">
            <div className="schedules-section">
              <h2>Pending Schedules ({pendingSchedules.length})</h2>
              <div className="schedules-list">
                {pendingSchedules.length === 0 ? (
                  <p className="no-data">No pending schedules</p>
                ) : (
                  pendingSchedules.map((schedule) => (
                    <div key={schedule.id} className="schedule-card detailed">
                      <div className="schedule-header">
                        {getStatusBadge(schedule.status)}
                        <span className="type-badge">
                          {schedule.donation_type === 'station' ? '🏢 At Station' : '🏠 Home Visit'}
                        </span>
                      </div>
                      <div className="schedule-body">
                        <p><strong>Donor:</strong> {schedule.donor?.user?.first_name} {schedule.donor?.user?.last_name}</p>
                        <p><strong>Email:</strong> {schedule.donor?.user?.email}</p>
                        <p><strong>Phone:</strong> {schedule.donor?.phone || 'N/A'}</p>
                        <p><strong>Location:</strong> {schedule.donor?.location || 'N/A'}</p>
                        <p><strong>Blood Type:</strong> {bloodTypeLabel(schedule.donor?.blood_type)}</p>
                        <p><strong>Scheduled:</strong> {formatDate(schedule.scheduled_date)}</p>
                      </div>
                      <div className="schedule-actions">
                        <button
                          className="btn-success"
                          onClick={() => {
                            setSelectedSchedule(schedule);
                            setShowMarkDoneModal(true);
                          }}
                        >
                          Mark as Done
                        </button>
                        <button
                          className="btn-danger"
                          onClick={() => handleCancel(schedule.id)}
                        >
                          Cancel Schedule
                        </button>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>

            <div className="schedules-section">
              <h2>Completed Donations ({doneSchedules.length})</h2>
              <div className="schedules-list">
                {doneSchedules.length === 0 ? (
                  <p className="no-data">No completed donations</p>
                ) : (
                  doneSchedules.map((schedule) => (
                    <div key={schedule.id} className="schedule-card detailed">
                      <div className="schedule-header">
                        {getStatusBadge(schedule.status)}
                      </div>
                      <div className="schedule-body">
                        <p><strong>Donor:</strong> {schedule.donor?.user?.first_name} {schedule.donor?.user?.last_name}</p>
                        <p><strong>Date:</strong> {formatDate(schedule.scheduled_date)}</p>
                        {schedule.record && (
                          <>
                            <p><strong>Hospital:</strong> {schedule.record.hospital?.name || 'Not specified'}</p>
                            <p><strong>Blood Amount:</strong> {schedule.record.blood_amount} units</p>
                          </>
                        )}
                      </div>
                      {schedule.record && (
                        <div className="schedule-actions">
                          <button
                            className="btn-info"
                            onClick={() => {
                              setSelectedSchedule(schedule);
                              setUpdateLivesData({ lives_saved: 1 });
                              setShowUpdateLivesModal(true);
                            }}
                          >
                            Update Lives Saved
                          </button>
                        </div>
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>

            <div className="schedules-section">
              <h2>Canceled Schedules ({canceledSchedules.length})</h2>
              <div className="schedules-list">
                {canceledSchedules.length === 0 ? (
                  <p className="no-data">No canceled schedules</p>
                ) : (
                  canceledSchedules.map((schedule) => (
                    <div key={schedule.id} className="schedule-card detailed">
                      <div className="schedule-header">
                        {getStatusBadge(schedule.status)}
                      </div>
                      <div className="schedule-body">
                        <p><strong>Donor:</strong> {schedule.donor?.user?.first_name} {schedule.donor?.user?.last_name}</p>
                        <p><strong>Scheduled Date:</strong> {formatDate(schedule.scheduled_date)}</p>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        )}

        {/* Hospitals Tab */}
        {activeTab === 'hospitals' && (
          <div className="tab-content">
            <div className="section-header">
              <h2>Hospitals ({hospitals.length})</h2>
              <button
                className="btn-primary"
                onClick={() => setShowAddHospital(!showAddHospital)}
              >
                {showAddHospital ? 'Cancel' : '+ Add Hospital'}
              </button>
            </div>

            {showAddHospital && (
              <div className="add-form">
                <h3>Add New Hospital</h3>
                <form onSubmit={handleAddHospital}>
                  <div className="form-row">
                    <div className="form-group">
                      <label>Hospital Name</label>
                      <input
                        type="text"
                        value={newHospital.name}
                        onChange={(e) => setNewHospital({ ...newHospital, name: e.target.value })}
                        placeholder="Enter hospital name"
                        required
                      />
                    </div>
                    <div className="form-group">
                      <label>Location</label>
                      <input
                        type="text"
                        value={newHospital.location}
                        onChange={(e) => setNewHospital({ ...newHospital, location: e.target.value })}
                        placeholder="Enter location (e.g., Woliso)"
                        required
                      />
                    </div>
                  </div>
                  <button type="submit" className="btn-primary">Add Hospital</button>
                </form>
              </div>
            )}

            <div className="hospitals-grid">
              {hospitals.map((hospital) => (
                <div key={hospital.id} className="hospital-card">
                  <h3>{hospital.name}</h3>
                  <p className="location">📍 {hospital.location}</p>
                  <div className="hospital-stats">
                    <div className="h-stat">
                      <span className="h-value">{hospital.total_blood_received}</span>
                      <span className="h-label">Blood Units</span>
                    </div>
                    <div className="h-stat">
                      <span className="h-value">{hospital.total_lives_saved}</span>
                      <span className="h-label">Lives Saved</span>
                    </div>
                  </div>
                  <p className="hospital-account-status">
                    {hospital.has_account ? 'Login account: enabled' : 'No login account'}
                  </p>
                  {accountForm.hospitalId === hospital.id ? (
                    <form onSubmit={handleCreateHospitalAccount} className="add-form">
                      <div className="form-group">
                        <label>Username</label>
                        <input
                          type="text"
                          value={accountForm.username}
                          onChange={(e) => setAccountForm({ ...accountForm, username: e.target.value })}
                          required
                        />
                      </div>
                      <div className="form-group">
                        <label>Password</label>
                        <input
                          type="password"
                          value={accountForm.password}
                          onChange={(e) => setAccountForm({ ...accountForm, password: e.target.value })}
                          required
                        />
                      </div>
                      <div className="form-group">
                        <label>Email (optional)</label>
                        <input
                          type="email"
                          value={accountForm.email}
                          onChange={(e) => setAccountForm({ ...accountForm, email: e.target.value })}
                        />
                      </div>
                      <button type="submit" className="btn-primary btn-sm">
                        {hospital.has_account ? 'Reset account' : 'Create account'}
                      </button>
                      <button
                        type="button"
                        className="btn-secondary btn-sm"
                        onClick={() => setAccountForm({ hospitalId: null, username: '', password: '', email: '' })}
                      >
                        Cancel
                      </button>
                    </form>
                  ) : (
                    <button
                      className="btn-info btn-sm"
                      onClick={() => setAccountForm({ hospitalId: hospital.id, username: '', password: '', email: '' })}
                    >
                      {hospital.has_account ? 'Reset login account' : 'Create login account'}
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Donors Tab */}
        {activeTab === 'donors' && (
          <div className="tab-content">
            <h2>All Donors ({donors.length})</h2>
            <div className="donors-table-container">
              <table className="donors-table">
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Email</th>
                    <th>Blood Type</th>
                    <th>Age</th>
                    <th>Weight</th>
                    <th>Donations</th>
                    <th>Lives Saved</th>
                    <th>Eligibility</th>
                    <th>Status</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {donors.length === 0 ? (
                    <tr>
                      <td colSpan="10" className="no-data">No donors registered yet</td>
                    </tr>
                  ) : (
                    donors.map((donor) => (
                      <tr key={donor.id}>
                        <td>{donor.user?.first_name} {donor.user?.last_name}</td>
                        <td>{donor.user?.email}</td>
                        <td>
                          {donor.blood_type ? (
                            <span className="blood-badge">{bloodTypeLabel(donor.blood_type)}</span>
                          ) : 'N/A'}
                        </td>
                        <td>{donor.age || 'N/A'}</td>
                        <td>{donor.weight ? `${donor.weight} kg` : 'N/A'}</td>
                        <td>{donor.total_donations}</td>
                        <td>{donor.lives_saved}</td>
                        <td>
                          <span className={donor.is_eligible ? 'badge-ok' : 'badge-warning'}
                                title={donor.eligibility_reason}>
                            {donor.is_eligible ? 'Eligible' : 'Not eligible'}
                          </span>
                        </td>
                        <td>
                          <span className={donor.is_active ? 'badge-ok' : 'badge-warning'}>
                            {donor.is_active ? 'Active' : 'Inactive'}
                          </span>
                        </td>
                        <td>
                          <button className="btn-sm btn-info" onClick={() => handleToggleDonor(donor)}>
                            {donor.is_active ? 'Deactivate' : 'Reactivate'}
                          </button>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* FEATURE 4: Blood Stock / Inventory Tab */}
        {activeTab === 'inventory' && (
          <div className="tab-content">
            <div className="section-header">
              <h2>Blood Stock by Hospital ({inventory.length})</h2>
              <button className="btn-primary" onClick={() => setShowSetStock(!showSetStock)}>
                {showSetStock ? 'Cancel' : '+ Set Stock'}
              </button>
            </div>
            <p className="hint">Stock below 5 units is marked as LOW STOCK. Blood is added here automatically when you mark a donation as done.</p>

            {showSetStock && (
              <div className="add-form">
                <h3>Set Blood Stock</h3>
                <form onSubmit={handleSetStock}>
                  <div className="form-row">
                    <div className="form-group">
                      <label>Hospital</label>
                      <select value={stockForm.hospital_id}
                        onChange={(e) => setStockForm({ ...stockForm, hospital_id: e.target.value })} required>
                        <option value="">Select hospital</option>
                        {hospitals.map((h) => (<option key={h.id} value={h.id}>{h.name}</option>))}
                      </select>
                    </div>
                    <div className="form-group">
                      <label>Blood Type</label>
                      <select value={stockForm.blood_type}
                        onChange={(e) => setStockForm({ ...stockForm, blood_type: e.target.value })}>
                        {BLOOD_TYPES.map((t) => (<option key={t} value={t}>{bloodTypeLabel(t)}</option>))}
                      </select>
                    </div>
                    <div className="form-group">
                      <label>Units Available</label>
                      <input type="number" min="0" value={stockForm.units_available}
                        onChange={(e) => setStockForm({ ...stockForm, units_available: parseInt(e.target.value) || 0 })} />
                    </div>
                  </div>
                  <button type="submit" className="btn-primary">Save Stock</button>
                </form>
              </div>
            )}

            <div className="donors-table-container">
              <table className="donors-table">
                <thead>
                  <tr>
                    <th>Hospital</th><th>Blood Type</th><th>Units</th><th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {inventory.length === 0 ? (
                    <tr><td colSpan="4" className="no-data">No stock recorded yet</td></tr>
                  ) : inventory.map((item) => (
                    <tr key={item.id}>
                      <td>{item.hospital_name}</td>
                      <td><span className="blood-badge">{bloodTypeLabel(item.blood_type)}</span></td>
                      <td>{item.units_available}</td>
                      <td>
                        <span className={item.low_stock ? 'badge-warning' : 'badge-ok'}>
                          {item.low_stock ? 'LOW STOCK' : 'OK'}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* FEATURE 9: Hospital Ranking Tab */}
        {activeTab === 'ranking' && (
          <div className="tab-content">
            <h2>Hospital Performance Ranking</h2>
            <p className="hint">Hospitals ranked by blood units received, then lives saved.</p>
            <div className="donors-table-container">
              <table className="donors-table">
                <thead>
                  <tr><th>Rank</th><th>Hospital</th><th>Location</th><th>Blood Units</th><th>Lives Saved</th></tr>
                </thead>
                <tbody>
                  {ranking.length === 0 ? (
                    <tr><td colSpan="5" className="no-data">No hospitals yet</td></tr>
                  ) : ranking.map((h) => (
                    <tr key={h.id}>
                      <td>{h.rank <= 3 ? ['🥇','🥈','🥉'][h.rank - 1] : `#${h.rank}`}</td>
                      <td><strong>{h.name}</strong></td>
                      <td>{h.location}</td>
                      <td>{h.total_blood_received}</td>
                      <td>{h.total_lives_saved}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* FEATURE 7: Analytics Tab */}
        {activeTab === 'analytics' && (
          <div className="tab-content">
            <h2>Analytics</h2>
            <div className="analytics-grid">
              <div className="chart-card">
                <h3>Donations per Month</h3>
                {(analytics?.monthly_donations || []).length === 0 ? (
                  <p className="no-data">No donations yet</p>
                ) : (
                  <div className="bar-chart">
                    {analytics.monthly_donations.map((m) => (
                      <div className="bar-row" key={m.month}>
                        <span className="bar-label">{m.month}</span>
                        <div className="bar-track">
                          <div className="bar-fill" style={{ width: `${Math.max(8, m.donations * 20)}px` }}></div>
                        </div>
                        <span className="bar-value">{m.donations}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
              <div className="chart-card">
                <h3>Donors by Blood Type</h3>
                {(analytics?.blood_type_distribution || []).length === 0 ? (
                  <p className="no-data">No donors yet</p>
                ) : (
                  <div className="bar-chart">
                    {analytics.blood_type_distribution.map((b) => (
                      <div className="bar-row" key={b.blood_type}>
                        <span className="bar-label">{bloodTypeLabel(b.blood_type)}</span>
                        <div className="bar-track">
                          <div className="bar-fill blood" style={{ width: `${Math.max(8, b.count * 20)}px` }}></div>
                        </div>
                        <span className="bar-value">{b.count}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
              <div className="chart-card">
                <h3>Donor Eligibility</h3>
                <div className="eligibility-summary">
                  <div className="eligible-box"><strong>{analytics?.eligible_donors || 0}</strong><span>Eligible to donate</span></div>
                  <div className="not-eligible-box"><strong>{analytics?.not_eligible_donors || 0}</strong><span>Not eligible</span></div>
                </div>
                <p className="hint">Donors must wait 8 weeks between donations. Deactivated donors are not eligible.</p>
              </div>
            </div>
          </div>
        )}

        {/* FEATURE 6: Activity Log Tab */}
        {activeTab === 'activity' && (
          <div className="tab-content">
            <h2>Recent Activity</h2>
            <p className="hint">A record of admin actions (last 100).</p>
            <div className="activity-list">
              {activity.length === 0 ? (
                <p className="no-data">No activity recorded yet</p>
              ) : activity.map((log) => (
                <div key={log.id} className="activity-item">
                  <span className="activity-dot"></span>
                  <div className="activity-body">
                    <strong>{log.action}</strong> <span className="activity-by">by {log.admin}</span>
                    <p>{log.details}</p>
                    <small>{formatDate(log.timestamp)}</small>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Mark Done Modal */}
        {showMarkDoneModal && selectedSchedule && (
          <div className="modal-overlay" onClick={() => setShowMarkDoneModal(false)}>
            <div className="modal-content" onClick={(e) => e.stopPropagation()}>
              <h3>Complete Donation</h3>
              <p className="modal-subtitle">
                Mark donation by {selectedSchedule.donor?.user?.first_name} as completed
              </p>
              <div className="form-group">
                <label>Hospital</label>
                <select
                  value={markDoneData.hospital_id}
                  onChange={(e) => setMarkDoneData({ ...markDoneData, hospital_id: e.target.value })}
                >
                  <option value="">Select Hospital</option>
                  {hospitals.map((h) => (
                    <option key={h.id} value={h.id}>{h.name}</option>
                  ))}
                </select>
              </div>
              <div className="form-group">
                <label>Blood Amount (units)</label>
                <input
                  type="number"
                  step="0.1"
                  min="0.5"
                  max="2"
                  value={markDoneData.blood_amount}
                  onChange={(e) => setMarkDoneData({ ...markDoneData, blood_amount: parseFloat(e.target.value) })}
                />
              </div>
              <div className="modal-actions">
                <button className="btn-success" onClick={handleMarkDone}>
                  Confirm Donation
                </button>
                <button className="btn-secondary" onClick={() => setShowMarkDoneModal(false)}>
                  Cancel
                </button>
              </div>
            </div>
          </div>
        )}

        {/* Update Lives Modal */}
        {showUpdateLivesModal && selectedSchedule?.record && (
          <div className="modal-overlay" onClick={() => setShowUpdateLivesModal(false)}>
            <div className="modal-content" onClick={(e) => e.stopPropagation()}>
              <h3>Update Lives Saved</h3>
              <p className="modal-subtitle">
                Record how many lives were saved from this donation
              </p>
              <div className="form-group">
                <label>Number of Lives Saved</label>
                <input
                  type="number"
                  min="1"
                  max="3"
                  value={updateLivesData.lives_saved}
                  onChange={(e) => setUpdateLivesData({ lives_saved: parseInt(e.target.value) || 1 })}
                />
                <small>Typically 1 donation can save up to 3 lives</small>
              </div>
              <div className="modal-actions">
                <button className="btn-success" onClick={handleUpdateLivesSaved}>
                  Update
                </button>
                <button className="btn-secondary" onClick={() => setShowUpdateLivesModal(false)}>
                  Cancel
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default AdminDashboard;
