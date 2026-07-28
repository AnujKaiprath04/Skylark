import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useAuth } from '../context/AuthContext';
import { useNavigate } from 'react-router-dom';
import { AnalyticsChart } from '../components/AnalyticsChart';
import { Plus, Trash2, Loader, LayoutGrid, DollarSign, TrendingUp, Users, Percent } from 'lucide-react';

interface Widget {
  id: string;
  name: string;
  type: string;
  dataset_id: string;
  config: {
    x_axis: string;
    y_axis: string;
    agg_func: string;
    title: string;
  };
}

interface DashboardData {
  id: string;
  name: string;
  layout_json: Widget[] | null;
}

export const Dashboard: React.FC = () => {
  const { token } = useAuth();
  const navigate = useNavigate();

  const [dashboard, setDashboard] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const fetchDashboard = async () => {
    try {
      const res = await axios.get('http://localhost:8000/api/v1/dashboards/dashboards', {
        headers: { Authorization: `Bearer ${token}` }
      });

      if (res.data.length > 0) {
        setDashboard(res.data[0]);
      } else {
        // Create default dashboard
        const newDash = await axios.post(
          'http://localhost:8000/api/v1/dashboards/dashboards',
          { name: 'Executive Overview', layout_json: [] },
          { headers: { Authorization: `Bearer ${token}` } }
        );
        setDashboard(newDash.data);
      }
    } catch (err) {
      setError('Failed to load dashboard.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDashboard();
  }, [token]);

  const handleDeleteWidget = async (widgetId: string) => {
    if (!dashboard) return;
    const updatedLayout = (dashboard.layout_json || []).filter((w) => w.id !== widgetId);
    
    try {
      const res = await axios.put(
        `http://localhost:8000/api/v1/dashboards/dashboards/${dashboard.id}`,
        { name: dashboard.name, layout_json: updatedLayout },
        { headers: { Authorization: `Bearer ${token}` } }
      );
      setDashboard(res.data);
    } catch (err) {
      setError('Failed to delete widget.');
    }
  };

  const stats = [
    { name: 'Total Revenue', value: '$12,456,230', change: '+12.3%', icon: DollarSign, color: 'text-emerald-500', bg: 'bg-emerald-500/10' },
    { name: 'Active Projects', value: '48', change: '+4.7%', icon: TrendingUp, color: 'text-sky-500', bg: 'bg-sky-500/10' },
    { name: 'New Customers', value: '1,240', change: '+18.2%', icon: Users, color: 'text-indigo-500', bg: 'bg-indigo-500/10' },
    { name: 'Growth Rate', value: '24.3%', change: '+2.1%', icon: Percent, color: 'text-violet-500', bg: 'bg-violet-500/10' },
  ];

  if (loading) {
    return (
      <div className="min-h-[400px] flex items-center justify-center">
        <Loader className="animate-spin h-8 w-8 text-sky-500" />
      </div>
    );
  }

  const widgets = dashboard?.layout_json || [];

  return (
    <div className="space-y-8">
      {/* Welcome message */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between space-y-4 sm:space-y-0">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100">
            {dashboard?.name || 'Executive Overview'}
          </h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1">
            Real-time enterprise metrics and performance indicators.
          </p>
        </div>

        <button
          onClick={() => navigate('/builder')}
          className="flex items-center justify-center px-4 py-2.5 bg-sky-500 hover:bg-sky-600 text-white font-semibold rounded-xl shadow-lg shadow-sky-500/20 transition-all duration-200"
        >
          <Plus className="mr-2 h-4 w-4" />
          Create Custom Widget
        </button>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
        {stats.map((stat) => {
          const Icon = stat.icon;
          return (
            <div key={stat.name} className="glass-card p-6 rounded-2xl flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-slate-500 dark:text-slate-400">
                  {stat.name}
                </p>
                <p className="text-2xl font-bold text-slate-800 dark:text-slate-100 mt-2">
                  {stat.value}
                </p>
                <span className="text-xs font-semibold text-emerald-500 mt-1 inline-block">
                  {stat.change} <span className="text-slate-400 font-normal">vs last month</span>
                </span>
              </div>
              <div className={`h-12 w-12 rounded-xl flex items-center justify-center ${stat.bg} ${stat.color}`}>
                <Icon className="h-6 w-6" />
              </div>
            </div>
          );
        })}
      </div>

      {/* Widgets Grid */}
      {widgets.length === 0 ? (
        <div className="glass-card p-12 rounded-2xl border border-slate-200/50 dark:border-slate-800/50 flex flex-col items-center justify-center text-center min-h-[300px]">
          <LayoutGrid className="h-16 w-16 text-slate-300 dark:text-slate-700" />
          <h3 className="font-semibold text-slate-700 dark:text-slate-300 mt-4">Empty Dashboard</h3>
          <p className="text-slate-500 dark:text-slate-500 text-sm mt-2 max-w-sm">
            You don't have any widgets saved. Click "Create Custom Widget" to build and save charts.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {widgets.map((widget) => (
            <WidgetLoader 
              key={widget.id} 
              widget={widget} 
              onDelete={() => handleDeleteWidget(widget.id)} 
              token={token || ''}
            />
          ))}
        </div>
      )}
    </div>
  );
};

// Helper component to load data for each widget independently
interface WidgetLoaderProps {
  widget: Widget;
  onDelete: () => void;
  token: string;
}

const WidgetLoader: React.FC<WidgetLoaderProps> = ({ widget, onDelete, token }) => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const fetchData = async () => {
      try {
        if (widget.type === 'heatmap') {
          const res = await axios.post(
            `http://localhost:8000/api/v1/analytics/datasets/${widget.dataset_id}/correlation`,
            {},
            { headers: { Authorization: `Bearer ${token}` } }
          );
          setData(res.data);
        } else {
          const res = await axios.post(
            `http://localhost:8000/api/v1/analytics/datasets/${widget.dataset_id}/group-by`,
            {
              group_by_column: widget.config.x_axis,
              agg_column: widget.config.y_axis,
              agg_function: widget.config.agg_func
            },
            { headers: { Authorization: `Bearer ${token}` } }
          );
          setData(res.data);
        }
      } catch (err) {
        setError('Failed to load widget data.');
      } finally {
        setLoading(false);
      }
    };

    fetchData();
  }, [widget, token]);

  return (
    <div className="glass-card p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/50 flex flex-col justify-between min-h-[380px]">
      <div className="flex items-center justify-between mb-4 border-b border-slate-200/50 dark:border-slate-800/50 pb-3">
        <div>
          <h3 className="font-semibold text-slate-800 dark:text-slate-100">{widget.name}</h3>
          <p className="text-xs text-slate-400 capitalize">{widget.type} chart</p>
        </div>
        <button 
          onClick={onDelete}
          className="p-1.5 text-slate-400 hover:text-red-500 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 transition"
        >
          <Trash2 className="h-4 w-4" />
        </button>
      </div>

      <div className="flex-1 flex items-center justify-center">
        {loading ? (
          <Loader className="animate-spin h-8 w-8 text-sky-500" />
        ) : error ? (
          <div className="text-red-500 text-sm flex items-center">
            <span className="italic">{error}</span>
          </div>
        ) : (
          <div className="w-full h-full">
            <AnalyticsChart
              type={widget.type}
              data={data}
              config={{
                x_axis: widget.config.x_axis,
                y_axis: widget.config.y_axis,
                title: widget.name
              }}
            />
          </div>
        )}
      </div>
    </div>
  );
};
export default Dashboard;
