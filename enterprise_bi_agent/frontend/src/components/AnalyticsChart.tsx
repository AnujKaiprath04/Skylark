import React, { useEffect, useRef } from 'react';
import * as echarts from 'echarts';
import Plotly from 'plotly.js-dist-min';

interface ChartProps {
  type: string;  # "bar" | "line" | "pie" | "scatter" | "heatmap"
  data: any[];
  config: {
    x_axis?: string;
    y_axis?: string;
    label_col?: string;
    value_col?: string;
    title?: string;
  };
}

export const AnalyticsChart: React.FC<ChartProps> = ({ type, data, config }) => {
  const chartRef = useRef<HTMLDivElement>(null);
  const echartsInstance = useRef<echarts.ECharts | null>(null);

  useEffect(() => {
    if (!chartRef.current || data.length === 0) return;

    const isPlotlyType = ['scatter', 'heatmap'].includes(type);

    if (isPlotlyType) {
      // Clean up ECharts if it was active
      if (echartsInstance.current) {
        echartsInstance.current.dispose();
        echartsInstance.current = null;
      }

      // Render Plotly
      if (type === 'scatter') {
        const trace = {
          x: data.map((d) => d[config.x_axis || '']),
          y: data.map((d) => d[config.y_axis || '']),
          mode: 'markers',
          type: 'scatter',
          marker: { color: '#0ea5e9', size: 10 }
        };
        const layout = {
          title: config.title || 'Scatter Plot',
          margin: { t: 40, r: 20, l: 40, b: 40 },
          paper_bgcolor: 'transparent',
          plot_bgcolor: 'transparent',
          font: { color: '#64748b' }
        };
        Plotly.newPlot(chartRef.current, [trace], layout, { responsive: true, displayModeBar: false });
      } else if (type === 'heatmap') {
        // Prepare correlation matrix or 2D density
        // Assuming data is correlation matrix structure
        const zData = data.matrix || [];
        const columns = data.columns || [];
        const trace = {
          z: zData,
          x: columns,
          y: columns,
          type: 'heatmap',
          colorscale: 'Viridis'
        };
        const layout = {
          title: config.title || 'Correlation Matrix',
          margin: { t: 40, r: 20, l: 80, b: 80 },
          paper_bgcolor: 'transparent',
          plot_bgcolor: 'transparent',
          font: { color: '#64748b' }
        };
        Plotly.newPlot(chartRef.current, [trace], layout, { responsive: true, displayModeBar: false });
      }
    } else {
      // Render ECharts
      if (!echartsInstance.current) {
        echartsInstance.current = echarts.init(chartRef.current);
      }

      let option: echarts.EChartsOption = {};

      const xData = data.map((d) => d[config.x_axis || config.label_col || '']);
      const yData = data.map((d) => d[config.y_axis || config.value_col || '']);

      if (type === 'bar') {
        option = {
          title: { text: config.title, textStyle: { color: '#64748b', fontSize: 14 } },
          tooltip: { trigger: 'axis' },
          xAxis: { type: 'category', data: xData },
          yAxis: { type: 'value' },
          series: [
            {
              data: yData,
              type: 'bar',
              itemStyle: { color: '#0ea5e9', borderRadius: [5, 5, 0, 0] }
            }
          ]
        };
      } else if (type === 'line') {
        option = {
          title: { text: config.title, textStyle: { color: '#64748b', fontSize: 14 } },
          tooltip: { trigger: 'axis' },
          xAxis: { type: 'category', data: xData },
          yAxis: { type: 'value' },
          series: [
            {
              data: yData,
              type: 'line',
              smooth: true,
              lineStyle: { color: '#6366f1', width: 3 },
              itemStyle: { color: '#6366f1' },
              areaStyle: {
                color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                  { offset: 0, color: 'rgba(99, 102, 241, 0.3)' },
                  { offset: 1, color: 'rgba(99, 102, 241, 0)' }
                ])
              }
            }
          ]
        };
      } else if (type === 'pie') {
        option = {
          title: { text: config.title, textStyle: { color: '#64748b', fontSize: 14 } },
          tooltip: { trigger: 'item' },
          series: [
            {
              type: 'pie',
              radius: '60%',
              data: data.map((d) => ({
                name: String(d[config.x_axis || config.label_col || '']),
                value: Number(d[config.y_axis || config.value_col || 0])
              })),
              emphasis: {
                itemStyle: {
                  shadowBlur: 10,
                  shadowOffsetX: 0,
                  shadowColor: 'rgba(0, 0, 0, 0.5)'
                }
              }
            }
          ]
        };
      }

      echartsInstance.current.setOption(option);
    }

    const handleResize = () => {
      if (echartsInstance.current) {
        echartsInstance.current.resize();
      }
    };

    window.addEventListener('resize', handleResize);

    return () => {
      window.removeEventListener('resize', handleResize);
      if (echartsInstance.current) {
        echartsInstance.current.dispose();
        echartsInstance.current = null;
      }
    };
  }, [type, data, config]);

  return <div ref={chartRef} className="w-full h-full min-h-[300px]" />;
};
