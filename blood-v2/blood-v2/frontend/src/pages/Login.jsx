import { useState } from 'react';
import { useNavigate, useLocation, Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import './Auth.css';

const Login = () => {
  const [formData, setFormData] = useState({ username: '', password: '' });
  const location = useLocation();
  const [loginType, setLoginType] = useState(location.state?.loginType || 'donor');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const { login } = useAuth();
  const navigate = useNavigate();

  const handleChange = (e) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
    setError('');
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    // Frontend validation
    if (!formData.username || !formData.password) {
      setError('Please fill in all fields');
      return;
    }

    setLoading(true);

    const result = await login(formData.username, formData.password, loginType);

    if (result.success) {
      if (loginType === 'hospital') {
        navigate('/hospitals');
      } else {
        // Dashboard will check and redirect to complete-profile if needed
        navigate('/dashboard');
      }
    } else {
      setError(result.error || 'Login failed. Please check your credentials.');
    }
    
    setLoading(false);
  };

  return (
    <div className="auth-container">
      <div className="auth-card">
        <h2>Login</h2>
        {error && <div className="error-message">{error}</div>}
        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label>Login as</label>
            <select
              name="loginType"
              value={loginType}
              onChange={(e) => { setLoginType(e.target.value); setError(''); }}
            >
              <option value="donor">Donor</option>
              <option value="hospital">Hospital</option>
            </select>
          </div>
          <div className="form-group">
            <label>Username</label>
            <input
              type="text"
              name="username"
              value={formData.username}
              onChange={handleChange}
              required
            />
          </div>
          <div className="form-group">
            <label>Password</label>
            <input
              type="password"
              name="password"
              value={formData.password}
              onChange={handleChange}
              required
            />
          </div>
          <button type="submit" disabled={loading} className="submit-btn">
            {loading ? 'Logging in...' : 'Login'}
          </button>
        </form>
        {loginType === 'hospital' ? (
          <p className="auth-link">
            Hospital accounts are created and controlled by the admin. Please contact your administrator.
          </p>
        ) : (
          <p className="auth-link">
            Don't have an account? <Link to="/register">Sign up as a donor</Link>
          </p>
        )}
      </div>
    </div>
  );
};

export default Login;


