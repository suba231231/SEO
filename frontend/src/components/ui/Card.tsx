import React from "react";

export type CardVariant = "default" | "glass" | "stat" | "interactive";

interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?: CardVariant;
}

export const Card: React.FC<CardProps> = ({
  variant = "default",
  className = "",
  onMouseMove,
  children,
  ...rest
}) => {
  const handleMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    if (variant === "interactive" || variant === "stat") {
      const rect = e.currentTarget.getBoundingClientRect();
      e.currentTarget.style.setProperty("--mx", `${e.clientX - rect.left}px`);
      e.currentTarget.style.setProperty("--my", `${e.clientY - rect.top}px`);
    }
    onMouseMove?.(e);
  };

  const variantCls =
    variant === "glass"
      ? "ui-card-glass"
      : variant === "interactive" || variant === "stat"
      ? "ui-card-interactive"
      : "";

  return (
    <div
      className={`ui-card ${variantCls} ${className}`.trim()}
      onMouseMove={handleMouseMove}
      {...rest}
    >
      {children}
    </div>
  );
};
