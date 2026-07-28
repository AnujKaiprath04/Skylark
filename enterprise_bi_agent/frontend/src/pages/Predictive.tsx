import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useAuth } from '../context/AuthContext';
import { AnalyticsChart } from '../components/AnalyticsChart';
import { 
  TrendingUp, 
  Settings2, 
  Brain, 
  Trash2, 
  Loader, 
  AlertCircle, 
  CheckCircle,
  Play,
  Activity
} from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';

interface Dataset {
  id: string;
  name: string;
  metadata_json: {
    columns: Array<{ name: string; type: string }>;
  } | null;
}

interface MLModel {
  id: string;
  name: string;
  dataset_id: string;
  model_type: string;
  features: string[];
  target: string;
  metrics: any;
  created_at: string;
}

export const Predictive: React.FC = () => {
  const { token } = useAuth();
  
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [models, setModels] = useState<MLModel[]>([]);
  const [selectedModelId, setSelectedModelId] = useState<string>('');
  
  // Model Training Form State
  const [modelName, setModelName] = useState('My Predictive Model');
  const [datasetId, setDatasetId] = useState('');
  const [modelType, setModelType] = useState('regression'); // 'regression' | 'classification' | 'forecast'
  const [features, setFeatures] = useState<string[]>([]);
  const [target, setTarget] = useState('');

  // Inference / Prediction State
  const [predictInputs, setPredictInputs] = useState<Record<string, string>>({});
  const [forecastPeriods, setForecastPeriods] = useState<number>(6);
  const [predictionResult, setPredictionResult] = useState<any>(null);
  const [forecastData, setForecastData] = useState<any[]>([]);

  // Page States
  const [training, setTraining] = useState(false);
  const [predicting, setPredicting] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const fetchDatasets = async () => {
    try {
      const res = await axios.get('http://localhost:8000/api/v1/datasets', {
        headers: { Authorization: `Bearer ${token}` }
      });
      setDatasets(res.data);
      if (res.data.length > 0) {
        setDatasetId(res.data[0].id);
      }
    } catch (err) {
      setError('Failed to load datasets.');
    }
  };

  const fetchModels = async () => {
    try {
      const res = await axios.get('http://localhost:8000/api/v1/ml', {
        headers: { Authorization: `Bearer ${token}` }
      });
      setModels(res.data);
    } catch (err) {
      console.error('Failed to load models');
    }
  };

  useEffect(() => {
    fetchDatasets();
    fetchModels();
  }, [token]);

  const selectedDataset = datasets.find(d => d.id === datasetId);
  const columns = selectedDataset?.metadata_json?.columns || [];

  const handleFeatureToggle = (colName: string) => {
    if (features.includes(colName)) {
      setFeatures(features.filter(f => f !== colName));
    } else {
      setFeatures([...features, colName]);
    }
  };

  const handleTrainModel = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!datasetId || features.length === 0 || !target) {
      setError('Please configure dataset, features, and target column.');
      return;
    }

    setTraining(true);
    setError('');
    setSuccess('');

    try {
      const res = await axios.post(
        'http://localhost:8000/api/v1/ml/train',
        {
          name: modelName,
          dataset_id: datasetId,
          model_type: modelType,
          features: features,
          target: target
        },
        { headers: { Authorization: `Bearer ${token}` } }
      );
      setSuccess('Model trained and saved successfully!');
      fetchModels();
      setSelectedModelId(res.data.id);
      // Reset form
      setFeatures([]);
      setTarget('');
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to train model.');
    } finally {
      setTraining(false);
    }
  };

  const handleDeleteModel = async (id: string) => {
    if (!confirm('Are you sure you want to delete this model?')) return;
    setError('');
    setSuccess('');

    try {
      await axios.delete(`http://localhost:8000/api/v1/ml/${id}`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setSuccess('Model deleted.');
      if (selectedModelId === id) {
        setSelectedModelId('');
        setPredictionResult(null);
        setForecastData([]);
      }
      fetchModels();
    } catch (err) {
      setError('Failed to delete model.');
    }
  };

  const selectedModel = models.find(m => m.id === selectedModelId);

  const handleRunPrediction = async () => {
    if (!selectedModel) return;
    setPredicting(true);
    setError('');
    setPredictionResult(null);
    setForecastData([]);

    try {
      let inputs: any = {};
      if (selectedModel.model_type === 'forecast') {
        inputs = forecastPeriods;
      } else {
        // Parse inputs to float/int
        Object.keys(predictInputs).forEach(key => {
          inputs[key] = parseFloat(predictInputs[key]);
        });
      }

      const res = await axios.post(
        'http://localhost:8000/api/v1/ml/predict',
        {
          model_id: selectedModel.id,
          inputs: inputs
        },
        { headers: { Authorization: `Bearer ${token}` } }
      );

      if (selectedModel.model_type === 'forecast') {
        // Format forecast dates and values for charting
        const formatted = res.data.forecast_dates.map((date: string, idx: number) => ({
          date,
          value: res.data.predictions[idx]
        }));
        setForecastData(formatted);
      } else {
        setPredictionResult(res.data.predictions[0]);
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Prediction request failed.');
    } finally {
      setPredicting(false);
    }
  };

  return (
    <div className="space-y-8">
      {/* Title */}
      <div>
        <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100">
          Predictive Analytics Studio
        </h1>
        <p className="text-slate-500 dark:text-slate-400 mt-1">
          Train custom Machine Learning models and run time-series forecasts on your datasets.
        </p>
      </div>

      {/* Notifications */}
      <AnimatePresence>
        {error && (
          <motion.div 
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            className="bg-red-50 dark:bg-red-950/20 border border-red-200 dark:border-red-800 text-red-600 dark:text-red-400 p-4 rounded-2xl flex items-center"
          >
            <AlertCircle className="mr-2 h-5 w-5" />
            {error}
          </motion.div>
        )}
        {success && (
          <motion.div 
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            className="bg-emerald-50 dark:bg-emerald-950/20 border border-emerald-200 dark:border-emerald-800 text-emerald-600 dark:text-emerald-400 p-4 rounded-2xl flex items-center"
          >
            <CheckCircle className="mr-2 h-5 w-5" />
            {success}
          </motion.div>
        )}
      </AnimatePresence>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Left Column: Models List & Train Form */}
        <div className="space-y-6 lg:col-span-1">
          {/* Models list */}
          <div className="glass-card p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/50">
            <h3 className="font-semibold text-slate-800 dark:text-slate-100 mb-4 flex items-center">
              <Brain className="mr-2 h-5 w-5 text-sky-500" />
              Trained Models
            </h3>
            {models.length === 0 ? (
              <p className="text-sm text-slate-400 text-center py-6">No models trained yet.</p>
            ) : (
              <div className="space-y-3">
                {models.map((model) => (
                  <div 
                    key={model.id}
                    onClick={() => {
                      setSelectedModelId(model.id);
                      setPredictionResult(null);
                      setForecastData([]);
                      setPredictInputs({});
                    }}
                    className={`p-4 rounded-xl border flex items-center justify-between cursor-pointer transition ${
                      selectedModelId === model.id 
                        ? 'border-sky-500 bg-sky-500/5' 
                        : 'border-slate-200 dark:border-slate-800 hover:bg-slate-100/50 dark:hover:bg-slate-800/50'
                    }`}
                  >
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-slate-800 dark:text-slate-200 truncate">
                        {model.name}
                      </p>
                      <p className="text-xs text-slate-400 mt-0.5 capitalize">
                        {model.model_type} • Target: {model.target}
                      </p>
                    </div>
                    <button 
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDeleteModel(model.id);
                      }}
                      className="p-1.5 text-slate-400 hover:text-red-500 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Model training form */}
          <div className="glass-card p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/50">
            <h3 className="font-semibold text-slate-800 dark:text-slate-100 mb-4 flex items-center">
              <Settings2 className="mr-2 h-5 w-5 text-sky-500" />
              Train New Model
            </h3>
            <form onSubmit={handleTrainModel} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">
                  Model Name
                </label>
                <input 
                  type="text" 
                  value={modelName}
                  onChange={(e) => setModelName(e.target.value)}
                  className="w-full text-sm bg-white/50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800 rounded-xl p-2.5 focus:ring-2 focus:ring-sky-500 outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">
                  Dataset Source
                </label>
                <select 
                  value={datasetId}
                  onChange={(e) => {
                    setDatasetId(e.target.value);
                    setFeatures([]);
                    setTarget('');
                  }}
                  className="w-full text-sm bg-white/50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800 rounded-xl p-2.5 focus:ring-2 focus:ring-sky-500 outline-none"
                >
                  <option value="">Select Dataset</option>
                  {datasets.map(d => (
                    <option key={d.id} value={d.id}>{d.name}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">
                  Model Type
                </label>
                <select 
                  value={modelType}
                  onChange={(e) => {
                    setModelType(e.target.value);
                    setFeatures([]);
                    setTarget('');
                  }}
                  className="w-full text-sm bg-white/50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800 rounded-xl p-2.5 focus:ring-2 focus:ring-sky-500 outline-none"
                >
                  <option value="regression">Regression (Numeric Target)</option>
                  <option value="classification">Classification (Categorical Target)</option>
                  <option value="forecast">Time-Series Forecasting (Date/Value)</option>
                </select>
              </div>

              {selectedDataset && (
                <>
                  {/* Select Features */}
                  <div>
                    <label className="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">
                      Select Input Features ({modelType === 'forecast' ? 'Select Date Column' : 'Select Features'})
                    </label>
                    <div className="max-h-[150px] overflow-y-auto space-y-2 border border-slate-200 dark:border-slate-800 rounded-xl p-3 bg-white/50 dark:bg-slate-900/50">
                      {columns.map(col => {
                        const isDate = col.type.includes('datetime') || col.name.toLowerCase().includes('date') || col.name.toLowerCase().includes('month');
                        const isNumeric = col.type.includes('float') || col.type.includes('int') || col.type.includes('num');
                        
                        // Restrict inputs based on model type
                        if (modelType === 'forecast' && !isDate) return null;
                        
                        return (
                          <label key={col.name} className="flex items-center space-x-3 text-sm text-slate-600 dark:text-slate-400">
                            <input 
                              type={modelType === 'forecast' ? 'radio' : 'checkbox'}
                              name={modelType === 'forecast' ? 'date_feature' : undefined}
                              checked={features.includes(col.name)}
                              onChange={() => {
                                if (modelType === 'forecast') {
                                  setFeatures([col.name]);
                                } else {
                                  handleFeatureToggle(col.name);
                                }
                              }}
                              className="rounded border-slate-300 text-sky-600 focus:ring-sky-500"
                            />
                            <span>{col.name} <span className="text-xs text-slate-400">({col.type})</span></span>
                          </label>
                        );
                      })}
                    </div>
                  </div>

                  {/* Select Target */}
                  <div>
                    <label className="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">
                      Select Target Column
                    </label>
                    <select 
                      value={target}
                      onChange={(e) => setTarget(e.target.value)}
                      className="w-full text-sm bg-white/50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800 rounded-xl p-2.5 focus:ring-2 focus:ring-sky-500 outline-none"
                    >
                      <option value="">Select Target</option>
                      {columns.map(col => {
                        // Restrict target based on type
                        const isNumeric = col.type.includes('float') || col.type.includes('int') || col.type.includes('num');
                        if (modelType === 'regression' && !isNumeric) return null;
                        if (modelType === 'forecast' && !isNumeric) return null;
                        if (features.includes(col.name)) return null; // Avoid target being in features
                        
                        return (
                          <option key={col.name} value={col.name}>{col.name} ({col.type})</option>
                        );
                      })}
                    </select>
                  </div>
                </>
              )}

              <button
                type="submit"
                disabled={training}
                className="w-full flex items-center justify-center py-2.5 bg-sky-500 hover:bg-sky-600 text-white rounded-xl font-semibold shadow-lg shadow-sky-500/20 transition disabled:opacity-50"
              >
                {training ? (
                  <Loader className="animate-spin h-5 w-5 mr-2" />
                ) : (
                  <Brain className="h-4 w-4 mr-2" />
                )}
                Train Model
              </button>
            </form>
          </div>
        </div>

        {/* Right Column: Model Details, Metrics & Inference Studio */}
        <div className="lg:col-span-2 space-y-6">
          {selectedModel ? (
            <div className="space-y-6">
              {/* Model details & metrics */}
              <div className="glass-card p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/50 grid grid-cols-1 md:grid-cols-2 gap-6">
                <div>
                  <h3 className="font-semibold text-slate-800 dark:text-slate-100 flex items-center">
                    <Activity className="mr-2 h-5 w-5 text-sky-500" />
                    Model Details: {selectedModel.name}
                  </h3>
                  <div className="mt-4 space-y-2 text-sm text-slate-600 dark:text-slate-400">
                    <p>Algorithm: <span className="font-semibold text-slate-800 dark:text-slate-200">Random Forest</span></p>
                    <p>Type: <span className="font-semibold text-slate-800 dark:text-slate-200 capitalize">{selectedModel.model_type}</span></p>
                    <p>Target: <span className="font-semibold text-slate-800 dark:text-slate-200">{selectedModel.target}</span></p>
                    <p>Features: <span className="font-semibold text-slate-800 dark:text-slate-200">{selectedModel.features.join(', ')}</span></p>
                  </div>
                </div>

                <div className="border-t md:border-t-0 md:border-l border-slate-200 dark:border-slate-800 md:pl-6 pt-6 md:pt-0">
                  <h3 className="font-semibold text-slate-800 dark:text-slate-100">Performance Metrics</h3>
                  <div className="mt-4 space-y-3">
                    {selectedModel.model_type === 'regression' && (
                      <div className="grid grid-cols-2 gap-4 text-center">
                        <div className="bg-slate-100/50 dark:bg-slate-900/50 p-3 rounded-xl">
                          <p className="text-xs text-slate-400">R-Squared</p>
                          <p className="text-xl font-bold text-sky-500 mt-1">
                            {selectedModel.metrics?.r2_score !== undefined ? Number(selectedModel.metrics.r2_score).toFixed(3) : 'N/A'}
                          </p>
                        </div>
                        <div className="bg-slate-100/50 dark:bg-slate-900/50 p-3 rounded-xl">
                          <p className="text-xs text-slate-400">RMSE</p>
                          <p className="text-xl font-bold text-sky-500 mt-1">
                            {selectedModel.metrics?.rmse !== undefined ? Number(selectedModel.metrics.rmse).toFixed(2) : 'N/A'}
                          </p>
                        </div>
                      </div>
                    )}
                    {selectedModel.model_type === 'classification' && (
                      <div className="bg-slate-100/50 dark:bg-slate-900/50 p-4 rounded-xl text-center">
                        <p className="text-xs text-slate-400">Overall Accuracy</p>
                        <p className="text-2xl font-bold text-indigo-500 mt-1">
                          {selectedModel.metrics?.accuracy !== undefined ? (Number(selectedModel.metrics.accuracy) * 100).toFixed(1) + '%' : 'N/A'}
                        </p>
                      </div>
                    )}
                    {selectedModel.model_type === 'forecast' && (
                      <div className="bg-slate-100/50 dark:bg-slate-900/50 p-4 rounded-xl text-center">
                        <p className="text-xs text-slate-400">Status</p>
                        <p className="text-2xl font-bold text-emerald-500 mt-1">
                          Active & Fit
                        </p>
                      </div>
                    )}
                  </div>
                </div>
              </div>

              {/* Inference Studio */}
              <div className="glass-card p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/50">
                <h3 className="font-semibold text-slate-800 dark:text-slate-100 mb-4">Run Prediction / Forecast</h3>
                
                {selectedModel.model_type === 'forecast' ? (
                  <div className="space-y-6">
                    {/* Period selection */}
                    <div className="flex items-center space-x-4">
                      <div className="flex-1">
                        <label className="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">
                          Forecast Periods
                        </label>
                        <select 
                          value={forecastPeriods}
                          onChange={(e) => setForecastPeriods(parseInt(e.target.value))}
                          className="w-full text-sm bg-white/50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800 rounded-xl p-3 focus:ring-2 focus:ring-sky-500 outline-none"
                        >
                          <option value={3}>3 Periods Ahead</option>
                          <option value={6}>6 Periods Ahead</option>
                          <option value={12}>12 Periods Ahead</option>
                          <option value={24}>24 Periods Ahead</option>
                        </select>
                      </div>

                      <button
                        onClick={handleRunPrediction}
                        disabled={predicting}
                        className="h-11 px-6 bg-sky-500 hover:bg-sky-600 text-white font-semibold rounded-xl mt-6 flex items-center shadow-lg shadow-sky-500/20 transition disabled:opacity-50"
                      >
                        {predicting ? <Loader className="animate-spin h-5 w-5 mr-2" /> : <Play className="h-4 w-4 mr-2" />}
                        Generate Forecast
                      </button>
                    </div>

                    {/* Render Forecast Line Chart */}
                    {forecastData.length > 0 && (
                      <div className="h-[320px] w-full mt-6">
                        <AnalyticsChart
                          type="line"
                          data={forecastData}
                          config={{
                            x_axis: 'date',
                            y_axis: 'value',
                            title: `Holt-Winters Trend Forecast (${selectedModel.target})`
                          }}
                        />
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="space-y-6">
                    {/* Feature input grid */}
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                      {selectedModel.features.map(feat => (
                        <div key={feat}>
                          <label className="block text-xs font-semibold text-slate-400 mb-2 truncate">
                            {feat}
                          </label>
                          <input 
                            type="number"
                            step="any"
                            value={predictInputs[feat] || ''}
                            onChange={(e) => setPredictInputs({
                              ...predictInputs,
                              [feat]: e.target.value
                            })}
                            placeholder="Enter numeric value"
                            className="w-full text-sm bg-white/50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800 rounded-xl p-3 focus:ring-2 focus:ring-sky-500 outline-none"
                          />
                        </div>
                      ))}
                    </div>

                    <div className="flex items-center justify-between border-t border-slate-200/50 dark:border-slate-800/50 pt-4">
                      <button
                        onClick={handleRunPrediction}
                        disabled={predicting}
                        className="px-6 py-2.5 bg-indigo-500 hover:bg-indigo-600 text-white font-semibold rounded-xl flex items-center shadow-lg shadow-indigo-500/20 transition disabled:opacity-50"
                      >
                        {predicting ? <Loader className="animate-spin h-5 w-5 mr-2" /> : <Play className="h-4 w-4 mr-2" />}
                        Execute Prediction
                      </button>

                      {predictionResult !== null && (
                        <div className="bg-sky-500/10 border border-sky-500/20 rounded-xl px-6 py-2">
                          <span className="text-xs text-slate-400 block text-right font-medium">Result</span>
                          <span className="text-xl font-bold text-sky-600 dark:text-sky-400">
                            {typeof predictionResult === 'number' ? predictionResult.toFixed(4) : String(predictionResult)}
                          </span>
                        </div>
                      )}
                    </div>
                  </div>
                )}
              </div>
            </div>
          ) : (
            <div className="glass-card p-12 rounded-2xl border border-slate-200/50 dark:border-slate-800/50 flex flex-col items-center justify-center text-center h-full min-h-[400px]">
              <Brain className="h-16 w-16 text-slate-300 dark:text-slate-700 animate-pulse" />
              <h3 className="font-semibold text-slate-700 dark:text-slate-300 mt-4">Select or Train a Model</h3>
              <p className="text-slate-500 dark:text-slate-500 text-sm mt-2 max-w-sm">
                Choose a model from the left sidebar to view its classification/regression statistics or train a new model to predict target columns from feature values.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
export default Predictive;
