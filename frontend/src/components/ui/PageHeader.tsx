import type { ReactNode } from "react";

interface PageHeaderProps {
  title: string;
  description: string;
  breadcrumb?: string;
  status?: ReactNode;
  actions?: ReactNode;
}

export function PageHeader({
  title,
  description,
  breadcrumb,
  status,
  actions,
}: PageHeaderProps) {
  return (
    <header className="sx-page-header">
      <div className="sx-page-header-main">
        {breadcrumb && <div className="sx-breadcrumb">{breadcrumb}</div>}
        <div className="sx-page-title-row">
          <h1 className="sx-page-title">{title}</h1>
          {status}
        </div>
        <p className="sx-page-desc">{description}</p>
      </div>
      {actions && <div className="sx-page-actions">{actions}</div>}
    </header>
  );
}
