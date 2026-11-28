import Icon from './Icon.jsx';
import { useLanguage } from '../i18n.js';

export default function ScreenHeader({ title, subtitle, onRefresh, refreshing = false, children }) {
  const { t } = useLanguage();
  return (
    <div className="page-heading">
      <div>
        <h1 className="page-title">{title}</h1>
        {subtitle && <p className="page-subtitle">{subtitle}</p>}
      </div>
      <div className="flex shrink-0 items-center gap-2">
        {children}
        {onRefresh && (
          <button type="button" className="btn-secondary" onClick={onRefresh} disabled={refreshing}>
            <Icon name="refresh" size={17} className={refreshing ? 'animate-spin' : ''} />
            {t('common.refresh')}
          </button>
        )}
      </div>
    </div>
  );
}
