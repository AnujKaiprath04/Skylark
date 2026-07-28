import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useAuth } from '../context/AuthContext';
import { useNavigate } from 'react-router-dom';
import { AnalyticsChart } from '../components/AnalyticsChart';
import { Save, ArrowLeft, BarChart2, Loader, AlertCircle } from 'lucide-react';

interface Dataset {
  id: string;
  name: string;
  metadata_json: {
    columns: Array<{ name: string; type: string }>;
  } | null;
}

export const DashboardBuilder: React.FC = () => {
  const { token } = useAuth();
  const navigate = useNavigate();

  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState('');
  const [chartName, setChartName] = useState('My Custom Chart');
  const [chartType, setChartType] = useState('bar'); # "bar" | "line" | "pie" | "scatter" | "heatmap"
  const [xAxis, setXAxis] = useState('');
  const [yAxis, setYAxis] = useState('');
  const [aggFunc, setAggFunc] = useState('mean');

  const [chartData, setChartData] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  // Fetch datasets
  useEffect(() => {
    axios.get('http://localhost:8000/api/v1/datasets', {
      headers: { Authorization: `Bearer ${token}` }
    })
    .then((res) => {
      setDatasets(res.data);
      if (res.data.length > 0) {
        setSelectedDatasetId(res.data[0].id);
      }
    })
    .catch(() => setError('Failed to load datasets.'));
  }, [token]);

  const selectedDataset = datasets.find((d) => d.id === selectedDatasetId);
  const columns = selectedDataset?.metadata_json?.columns || [];

  const handleGenerateChart = async () => {
    if (!selectedDatasetId || !xAxis || (!yAxis && chartType !== 'heatmap')) return;
    setLoading(true);
    setError('');

    try {
      if (chartType === 'heatmap') {
        const res = await axios.post(
          `http://localhost:8000/api/v1/analytics/datasets/${selectedDatasetId}/correlation`,
          {},
          { headers: { Authorization: `Bearer ${token}` } }
        );
        setChartData(res.data);
      } else {
        const res = await axios.post(
          `http://localhost:8000/api/v1/analytics/datasets/${selectedDatasetId}/group-by`,
          {
            group_by_column: xAxis,
            agg_column: yAxis,
            agg_function: aggFunc
          },
          { headers: { Authorization: `Bearer ${token}` } }
        );
        setChartData(res.data);
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to generate chart.');
    } finally {
      setLoading(false);
    }
  };

  const handleSaveChart = async () => {
    if (chartData.length === 0) return;
    setSaving(true);
    setError('');

    try {
      // Save chart configuration to backend
      const chartConfig = {
        x_axis: xAxis,
        y_axis: yAxis,
        agg_func: aggFunc,
        title: chartName
      };

      await axios.post(
        'http://localhost:8000/api/v1/dashboards/charts',
        {
          name: chartName,
          type: chartType,
          dataset_id: selectedDatasetId,
          config: chartConfig
        },
        { headers: { Authorization: `Bearer ${token}` } }
      );

      // Fetch existing dashboards to add this widget
      const dashRes = await axios.get('http://localhost:8000/api/v1/dashboards/dashboards', {
        headers: { Authorization: `Bearer ${token}` }
      });

      let dashboardId = '';
      if (dashRes.data.length === 0) {
        // Create default dashboard
        const newDash = await axios.post(
          'http://localhost:8000/api/v1/dashboards/dashboards',
          { name: 'Executive Overview', layout_json: [] },
          { headers: { Authorization: `Bearer ${token}` } }
        );
        dashboardId = newDash.data.id;
      } else {
        dashboardId = dashRes.data[0].id;
      }

      // Add widget to dashboard layout
      const dash = await axios.get(`http://localhost:8000/api/v1/dashboards/dashboards/${dashboardId}`, {
        headers: { Authorization: `Bearer ${token}` }
      });

      const currentLayout = dash.data.layout_json || [];
      const newWidget = {
        id: `widget_${Date.now()}`,
        name: chartName,
        type: chartType,
        dataset_id: selectedDatasetId,
        config: chartConfig,
        w: 6,
        h: 4
      };

      await axios.put(
        `http://localhost:8000/api/v1/dashboards/dashboards/${dashboardId}`,
        {
          name: dash.data.name,
          layout_json: [...currentLayout, newWidget]
        },
        { headers: { Authorization: `Bearer ${token}` } }
      );

      navigate('/');
    } catch (err: any) {
      setError('Failed to save chart to dashboard.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center space-x-4">
          <button 
            onClick={() => navigate('/')}
            className="p-2 rounded-xl text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
          >
            <ArrowLeft className="h-5 w-5" />
          </button>
          <div>
            <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100">
              Widget Builder
            </h1>
            <p className="text-slate-500 dark:text-slate-400 mt-1">
              Configure queries and design custom visualizations.
            </p>
          </div>
        </div>
      </div>

      {error && (
        <div className="bg-red-50 dark:bg-red-950/20 border border-red-200 dark:border-red-800 text-red-600 dark:text-red-400 p-4 rounded-xl flex items-center">
          <AlertCircle className="mr-2 h-5 w-5" />
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Left Column: Configuration Controls */}
        <div className="glass-card p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/50 space-y-6">
          <h3 className="font-semibold text-slate-800 dark:text-slate-100">Configuration</h3>

          {/* Chart Title */}
          <div>
            <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-2">
              Widget Title
            </label>
            <input 
              type="text" 
              value={chartName}
              onChange={(e) => setChartName(e.target.value)}
              className="w-full text-sm bg-white/50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800 rounded-xl p-3 focus:ring-2 focus:ring-sky-500 outline-none"
            />
          </div>

          {/* Select Dataset */}
          <div>
            <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-2">
              Dataset Source
            </label>
            <select
              value={selectedDatasetId}
              onChange={(e) => {
                setSelectedDatasetId(e.target.value);
                setXAxis('');
                setYAxis('');
                setChartData([]);
              }}
              className="w-full text-sm bg-white/50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800 rounded-xl p-3 focus:ring-2 focus:ring-sky-500 outline-none"
            >
              {datasets.map((d) => (
                <option key={d.id} value={d.id}>{d.name}</option>
              ))}
            </select>
          </div>

          {/* Chart Type */}
          <div>
            <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-2">
              Visualization Type
            </label>
            <select
              value={chartType}
              onChange={(e) => {
                setChartType(e.target.value);
                setChartData([]);
              }}
              className="w-full text-sm bg-white/50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800 rounded-xl p-3 focus:ring-2 focus:ring-sky-500 outline-none"
            >
              <option value="bar">Bar Chart</option>
              <option value="line">Line Chart</option>
              <option value="pie">Pie Chart</option>
              <option value="scatter">Scatter Plot</option>
              <option value="heatmap">Correlation Heatmap</option>
            </select>
          </div>

          {chartType !== 'heatmap' && (
            <>
              {/* X Axis */}
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-2">
                  X-Axis (Group By)
                </label>
                <select
                  value={xAxis}
                  onChange={(e) => setXAxis(e.target.value)}
                  className="w-full text-sm bg-white/50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800 rounded-xl p-3 focus:ring-2 focus:ring-sky-500 outline-none"
                >
                  <option value="">Select Column</option>
                  {columns.map((c) => (
                    <option key={c.name} value={c.name}>{c.name} ({c.type})</option>
                  ))}
                </select>
              </div>

              {/* Y Axis */}
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-2">
                  Y-Axis (Aggregate Value)
                </label>
                <select
                  value={yAxis}
                  onChange={(e) => setYAxis(e.target.value)}
                  className="w-full text-sm bg-white/50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800 rounded-xl p-3 focus:ring-2 focus:ring-sky-500 outline-none"
                >
                  <option value="">Select Column</option>
                  {columns.map((c) => (
                    <option key={c.name} value={c.name}>{c.name} ({c.type})</option>
                  ))}
                </select>
              </div>

              {/* Aggregation Function */}
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-2">
                  Aggregation Function
                </label>
                <select
                  value={aggFunc}
                  onChange={(e) => setAggFunc(e.target.value)}
                  className="w-full text-sm bg-white/50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800 rounded-xl p-3 focus:ring-2 focus:ring-sky-500 outline-none"
                >
                  <option value="mean">Average (Mean)</option>
                  <option value="sum">Sum</option>
                  <option value="count">Count</option>
                  <option value="min">Minimum</option>
                  <option value="max">Maximum</option>
                </select>
              </div>
            </>
          )}

          <button
            onClick={handleGenerateChart}
            disabled={loading}
            className="w-full flex items-center justify-center py-3 bg-sky-500 hover:bg-sky-600 text-white rounded-xl font-semibold shadow-lg shadow-sky-500/20 transition disabled:opacity-50"
          >
            {loading && <Loader className="animate-spin h-5 w-5 mr-2" />}
            Generate Preview
          </button>
        </div>

        {/* Right Column: Visualization Preview */}
        <div className="lg:col-span-2 space-y-6 flex flex-col">
          <div className="glass-card p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/50 flex-1 flex flex-col justify-between min-h-[400px]">
            <div>
              <h3 className="font-semibold text-slate-800 dark:text-slate-100">Widget Preview</h3>
              <p className="text-xs text-slate-400 mt-0.5">Rendered visualization of your current config.</p>
            </div>

            <div className="flex-1 flex items-center justify-center">
              {loading ? (
                <Loader className="animate-spin h-8 w-8 text-sky-500" />
              ) : chartData.length > 0 ? (
                <div className="w-full h-full">
                  <AnalyticsChart
                    type={chartType}
                    data={chartData}
                    config={{
                      x_axis: xAxis,
                      y_axis: yAxis,
                      title: chartName
                    }}
                  />
                </div>
              ) : (
                <div className="text-slate-400 dark:text-slate-600 flex flex-col items-center">
                  <BarChart2 className="h-16 w-16 mb-2" />
                  Configure X/Y axis and click "Generate Preview"
                </div>
              )}
            </div>

            {chartData.length > 0 && (
              <div className="pt-4 border-t border-slate-200/50 dark:border-slate-800/50 flex justify-end">
                <button
                  onClick={handleSaveChart}
                  disabled={saving}
                  className="flex items-center px-6 py-2.5 bg-indigo-500 hover:bg-indigo-600 text-white rounded-xl font-semibold shadow-lg shadow-indigo-500/20 transition disabled:opacity-50"
                >
                  {saving ? (
                    <Loader className="animate-spin h-5 w-5 mr-2" />
                  ) : (
                    <Save className="h-4 w-4 mr-2" />
                  )}
                  Save to Dashboard
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
export default DashboardBuilder;
