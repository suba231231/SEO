import React from "react";
import { Loader2 } from "lucide-react";

export type ButtonVariant = "primary" | "secondary" | "ghost" | "danger" | "icon";

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: "sm" | "md";
  loading?: boolean;
}

export const Button: React.FC<ButtonProps> = ({
  variant = "secondary",
  size = "md",
  loading = false,
  disabled,
  className = "",
  children,
  ...rest
}) => {
  const vClass =
    variant === "icon"
      ? "ui-btn-ghost ui-btn-icon"
      : `ui-btn-${variant}`;
  const sClass = size === "sm" && variant !== "icon" ? "ui-btn-sm" : "";

  return (
    <button
      className={`ui-btn ${vClass} ${sClass} ${className}`.trim()}
      disabled={disabled || loading}
      {...rest}
    >
      {loading && <Loader2 size={15} className="spin" aria-hidden="true" />}
      {children}
    </button>
  );
};
