import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { useAuth } from '../context/AuthContext';
import { 
  Upload, 
  Trash2, 
  Settings, 
  Play, 
  Table as TableIcon, 
  Loader, 
  AlertCircle, 
  CheckCircle,
  FileSpreadsheet
} from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';

interface Dataset {
  id: string;
  name: string;
  storage_type: string;
  file_path: string;
  metadata_json: {
    row_count: number;
    col_count: number;
    columns: Array<{
      name: string;
      type: string;
      missing_count: number;
      missing_pct: number;
      min?: number;
      max?: number;
      mean?: number;
    }>;
  } | null;
  created_at: string;
}

export const DataManager: React.FC = () => {
  const { token } = useAuth();
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [selectedDataset, setSelectedDataset] = useState<Dataset | null>(null);
  const [previewData, setPreviewData] = useState<any[]>([]);
  const [uploading, setUploading] = useState(false);
  const [cleaning, setCleaning] = useState(false);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  
  // ETL Config State
  const [removeDuplicates, setRemoveDuplicates] = useState(true);
  const [handleMissing, setHandleMissing] = useState('drop'); // 'drop' | 'mean' | 'median' | 'mode'
  const [detectOutliers, setDetectOutliers] = useState(false);
  const [outlierMethod, setOutlierMethod] = useState('z_score');

  const fileInputRef = useRef<HTMLInputElement>(null);

  const fetchDatasets = async () => {
    try {
      const res = await axios.get('http://localhost:8000/api/v1/datasets', {
        headers: { Authorization: `Bearer ${token}` }
      });
      setDatasets(res.data);
    } catch (err: any) {
      setError('Failed to load datasets.');
    }
  };

  useEffect(() => {
    fetchDatasets();
  }, [token]);

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const formData = new FormData();
    formData.append('file', file);
    setUploading(true);
    setError('');
    setSuccess('');

    try {
      await axios.post('http://localhost:8000/api/v1/datasets/upload', formData, {
        headers: { 
          Authorization: `Bearer ${token}`,
          'Content-Type': 'multipart/form-data'
        }
      });
      setSuccess('Dataset uploaded and profiled successfully!');
      fetchDatasets();
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to upload dataset.');
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleDeleteDataset = async (id: string) => {
    if (!confirm('Are you sure you want to delete this dataset?')) return;
    setError('');
    setSuccess('');

    try {
      await axios.delete(`http://localhost:8000/api/v1/datasets/${id}`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setSuccess('Dataset deleted successfully.');
      if (selectedDataset?.id === id) {
        setSelectedDataset(null);
        setPreviewData([]);
      }
      fetchDatasets();
    } catch (err: any) {
      setError('Failed to delete dataset.');
    }
  };

  const handleSelectDataset = async (dataset: Dataset) => {
    setSelectedDataset(dataset);
    setPreviewLoading(true);
    setError('');
    setSuccess('');

    try {
      const res = await axios.get(`http://localhost:8000/api/v1/datasets/${dataset.id}/preview`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setPreviewData(res.data);
    } catch (err: any) {
      setError('Failed to load dataset preview.');
      setPreviewData([]);
    } finally {
      setPreviewLoading(false);
    }
  };

  const handleRunETL = async () => {
    if (!selectedDataset) return;
    setCleaning(true);
    setError('');
    setSuccess('');

    try {
      const res = await axios.post(
        `http://localhost:8000/api/v1/datasets/${selectedDataset.id}/clean`,
        {
          remove_duplicates: removeDuplicates,
          handle_missing: handleMissing,
          detect_outliers: detectOutliers,
          outlier_method: outlierMethod
        },
        { headers: { Authorization: `Bearer ${token}` } }
      );
      
      const audit = res.data.results;
      setSuccess(
        `Data cleaned successfully! Removed ${audit.removed_duplicates} duplicates and ${audit.removed_missing_rows} missing-value rows. Capped ${audit.capped_outliers} outliers.`
      );
      
      // Refresh current dataset and list
      fetchDatasets();
      // Re-fetch preview
      handleSelectDataset(selectedDataset);
    } catch (err: any) {
      setError(err.response?.data?.detail || 'ETL Job failed.');
    } finally {
      setCleaning(false);
    }
  };

  return (
    <div className="space-y-8">
      {/* Title */}
      <div>
        <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100">
          Data Management & ETL Engine
        </h1>
        <p className="text-slate-500 dark:text-slate-400 mt-1">
          Upload your raw CSV/Excel/JSON files, inspect schemas, and clean your datasets.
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
        {/* Left Column: Upload & Datasets list */}
        <div className="space-y-6 lg:col-span-1">
          {/* Upload card */}
          <div className="glass-card p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/50">
            <h3 className="font-semibold text-slate-800 dark:text-slate-100 mb-4">Upload Dataset</h3>
            <div 
              onClick={() => fileInputRef.current?.click()}
              className="border-2 border-dashed border-slate-300 dark:border-slate-800 rounded-xl p-8 flex flex-col items-center justify-center cursor-pointer hover:border-sky-500 dark:hover:border-sky-500 transition duration-200"
            >
              {uploading ? (
                <Loader className="animate-spin h-10 w-10 text-sky-500" />
              ) : (
                <Upload className="h-10 w-10 text-slate-400" />
              )}
              <span className="text-sm font-medium text-slate-600 dark:text-slate-400 mt-3 text-center">
                Click to browse CSV, Excel, or JSON
              </span>
              <input 
                type="file" 
                ref={fileInputRef} 
                onChange={handleFileUpload} 
                className="hidden" 
                accept=".csv,.xlsx,.xls,.json"
              />
            </div>
          </div>

          {/* Datasets List */}
          <div className="glass-card p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/50">
            <h3 className="font-semibold text-slate-800 dark:text-slate-100 mb-4">Your Datasets</h3>
            {datasets.length === 0 ? (
              <p className="text-sm text-slate-400 text-center py-6">No datasets uploaded yet.</p>
            ) : (
              <div className="space-y-3">
                {datasets.map((dataset) => (
                  <div 
                    key={dataset.id}
                    onClick={() => handleSelectDataset(dataset)}
                    className={`p-4 rounded-xl border flex items-center justify-between cursor-pointer transition ${
                      selectedDataset?.id === dataset.id 
                        ? 'border-sky-500 bg-sky-500/5' 
                        : 'border-slate-200 dark:border-slate-800 hover:bg-slate-100/50 dark:hover:bg-slate-800/50'
                    }`}
                  >
                    <div className="flex items-center space-x-3 min-w-0">
                      <FileSpreadsheet className="h-5 w-5 text-sky-500 flex-shrink-0" />
                      <div className="min-w-0">
                        <p className="text-sm font-semibold text-slate-800 dark:text-slate-200 truncate">
                          {dataset.name}
                        </p>
                        <p className="text-xs text-slate-400 mt-0.5">
                          {dataset.metadata_json?.row_count || 0} rows • {dataset.metadata_json?.col_count || 0} cols
                        </p>
                      </div>
                    </div>
                    <button 
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDeleteDataset(dataset.id);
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
        </div>

        {/* Right Column: Schema, Preview & Cleaning Config */}
        <div className="lg:col-span-2 space-y-6">
          {selectedDataset ? (
            <div className="space-y-6">
              {/* Dataset Details & Cleaning Config */}
              <div className="glass-card p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/50 grid grid-cols-1 md:grid-cols-2 gap-6">
                <div>
                  <h3 className="font-semibold text-slate-800 dark:text-slate-100 flex items-center">
                    <TableIcon className="mr-2 h-5 w-5 text-sky-500" />
                    Dataset Details: {selectedDataset.name}
                  </h3>
                  <div className="mt-4 space-y-2 text-sm text-slate-600 dark:text-slate-400">
                    <p>Rows: <span className="font-semibold text-slate-800 dark:text-slate-200">{selectedDataset.metadata_json?.row_count}</span></p>
                    <p>Columns: <span className="font-semibold text-slate-800 dark:text-slate-200">{selectedDataset.metadata_json?.col_count}</span></p>
                    <p>Uploaded: <span className="font-semibold text-slate-800 dark:text-slate-200">{new Date(selectedDataset.created_at).toLocaleDateString()}</span></p>
                  </div>
                </div>

                {/* ETL settings */}
                <div className="border-t md:border-t-0 md:border-l border-slate-200 dark:border-slate-800 md:pl-6 pt-6 md:pt-0">
                  <h3 className="font-semibold text-slate-800 dark:text-slate-100 flex items-center">
                    <Settings className="mr-2 h-5 w-5 text-sky-500" />
                    ETL Cleaning Config
                  </h3>
                  <div className="mt-4 space-y-4">
                    <label className="flex items-center space-x-3 text-sm text-slate-600 dark:text-slate-400">
                      <input 
                        type="checkbox" 
                        checked={removeDuplicates} 
                        onChange={(e) => setRemoveDuplicates(e.target.checked)}
                        className="rounded border-slate-300 text-sky-600 focus:ring-sky-500"
                      />
                      <span>Remove Duplicates</span>
                    </label>

                    <div>
                      <label className="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">
                        Handle Missing Values
                      </label>
                      <select 
                        value={handleMissing}
                        onChange={(e) => setHandleMissing(e.target.value)}
                        className="w-full text-sm bg-white/50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800 rounded-lg p-2 focus:ring-2 focus:ring-sky-500 outline-none"
                      >
                        <option value="drop">Drop Rows with Missing Values</option>
                        <option value="mean">Impute with Mean (Numeric only)</option>
                        <option value="median">Impute with Median (Numeric only)</option>
                        <option value="mode">Impute with Mode (Numeric only)</option>
                      </select>
                    </div>

                    <div className="space-y-2">
                      <label className="flex items-center space-x-3 text-sm text-slate-600 dark:text-slate-400">
                        <input 
                          type="checkbox" 
                          checked={detectOutliers} 
                          onChange={(e) => setDetectOutliers(e.target.checked)}
                          className="rounded border-slate-300 text-sky-600 focus:ring-sky-500"
                        />
                        <span>Handle Outliers (Cap to bounds)</span>
                      </label>

                      {detectOutliers && (
                        <select 
                          value={outlierMethod}
                          onChange={(e) => setOutlierMethod(e.target.value)}
                          className="w-full text-sm bg-white/50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800 rounded-lg p-2 focus:ring-2 focus:ring-sky-500 outline-none mt-2"
                        >
                          <option value="z_score">Z-Score Threshold (&gt; 3 std)</option>
                          <option value="iqr">IQR Threshold (1.5 * IQR)</option>
                        </select>
                      )}
                    </div>

                    <button
                      onClick={handleRunETL}
                      disabled={cleaning}
                      className="w-full flex items-center justify-center py-2 px-4 bg-sky-500 hover:bg-sky-600 text-white rounded-xl font-semibold shadow-lg shadow-sky-500/20 transition disabled:opacity-50"
                    >
                      {cleaning ? (
                        <Loader className="animate-spin h-5 w-5 mr-2" />
                      ) : (
                        <Play className="h-4 w-4 mr-2" />
                      )}
                      Run ETL Pipeline
                    </button>
                  </div>
                </div>
              </div>

              {/* Data Preview Table */}
              <div className="glass-card p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/50 overflow-hidden">
                <h3 className="font-semibold text-slate-800 dark:text-slate-100 mb-4">Data Preview</h3>
                {previewLoading ? (
                  <div className="flex items-center justify-center py-12">
                    <Loader className="animate-spin h-8 w-8 text-sky-500" />
                  </div>
                ) : previewData.length === 0 ? (
                  <p className="text-sm text-slate-400 text-center py-6">No preview available.</p>
                ) : (
                  <div className="overflow-x-auto max-h-[350px] overflow-y-auto">
                    <table className="min-w-full divide-y divide-slate-200 dark:divide-slate-800 text-left text-xs">
                      <thead className="bg-slate-100/50 dark:bg-slate-800/50 sticky top-0">
                        <tr>
                          {Object.keys(previewData[0]).map((key) => (
                            <th key={key} className="px-4 py-3 font-semibold text-slate-700 dark:text-slate-300 border-b border-slate-200 dark:border-slate-800">
                              {key}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                        {previewData.map((row, idx) => (
                          <tr key={idx} className="hover:bg-slate-50/50 dark:hover:bg-slate-900/50">
                            {Object.values(row).map((val: any, colIdx) => (
                              <td key={colIdx} className="px-4 py-3 text-slate-600 dark:text-slate-400 whitespace-nowrap truncate max-w-[200px]">
                                {val === null || val === undefined ? (
                                  <span className="text-slate-400 italic">null</span>
                                ) : (
                                  String(val)
                                )}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          ) : (
            <div className="glass-card p-12 rounded-2xl border border-slate-200/50 dark:border-slate-800/50 flex flex-col items-center justify-center text-center h-full min-h-[400px]">
              <TableIcon className="h-16 w-16 text-slate-300 dark:text-slate-700" />
              <h3 className="font-semibold text-slate-700 dark:text-slate-300 mt-4">Select a Dataset</h3>
              <p className="text-slate-500 dark:text-slate-500 text-sm mt-2 max-w-sm">
                Choose a dataset from the list or upload a new one to inspect details, preview rows, and configure your cleaning pipeline.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
export default DataManager;
