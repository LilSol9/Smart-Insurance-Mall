import React from 'react';
import ReactDOM from 'react-dom/client';
import { ConfigProvider, theme } from 'antd';
import 'antd/dist/reset.css';
import App from './App';
import './theme.css';
import './styles.css';

// antd 深色主题：与 theme.css 的 :root 令牌一一对齐（深墨蓝 #0B1424 + 黄铜金 #E3B25B）
ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <ConfigProvider
      theme={{
        algorithm: theme.darkAlgorithm,
        token: {
          colorPrimary: '#E3B25B',
          colorInfo: '#E3B25B',
          colorLink: '#E3B25B',
          colorSuccess: '#6FD3A0',
          colorError: '#F08A6E',
          colorWarning: '#E3B25B',
          colorBgBase: '#0B1424',
          colorTextBase: '#F5F1E8',
          colorTextLightSolid: '#0B1424',
          colorBgContainer: '#111C2E',
          colorBgElevated: '#16233A',
          colorBgLayout: '#0B1424',
          colorBorder: '#2C3A55',
          colorBorderSecondary: '#26324A',
          colorTextPlaceholder: '#7E8AA0',
          colorFillSecondary: 'rgba(227, 178, 91, 0.10)',
          colorFillTertiary: 'rgba(255, 255, 255, 0.05)',
          borderRadius: 10,
          borderRadiusLG: 14,
          fontSize: 14,
          fontFamily:
            '"Inter", "PingFang SC", "HarmonyOS Sans SC", "Microsoft YaHei", "Segoe UI", sans-serif',
          boxShadow: '0 24px 60px -20px rgba(0, 0, 0, 0.7)',
          boxShadowSecondary: '0 24px 60px -20px rgba(0, 0, 0, 0.7)',
          controlHeightLG: 44,
        },
        components: {
          Button: {
            primaryShadow: 'none',
            defaultShadow: 'none',
            dangerShadow: 'none',
            fontWeight: 600,
          },
          Modal: {
            contentBg: '#16233A',
            headerBg: 'transparent',
            titleColor: '#F5F1E8',
            titleFontSize: 16,
          },
          Segmented: {
            trackBg: '#0B1424',
            itemColor: '#C9D2DF',
            itemHoverColor: '#F5F1E8',
            itemHoverBg: 'rgba(227, 178, 91, 0.10)',
            itemSelectedBg: '#E3B25B',
            itemSelectedColor: '#0B1424',
          },
          Input: {
            activeBorderColor: '#E3B25B',
            hoverBorderColor: '#E3B25B',
            activeShadow: '0 0 0 3px rgba(227, 178, 91, 0.14)',
          },
          Form: {
            labelColor: '#C9D2DF',
          },
        },
      }}
    >
      <App />
    </ConfigProvider>
  </React.StrictMode>,
);
