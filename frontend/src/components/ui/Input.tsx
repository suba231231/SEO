import React, { useId } from "react";

interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
}

export const Input: React.FC<InputProps> = ({
  label,
  error,
  id,
  className = "",
  ...rest
}) => {
  const autoId = useId();
  const inputId = id || autoId;
  return (
    <div className="ui-field">
      {label && (
        <label className="ui-label" htmlFor={inputId}>
          {label}
        </label>
      )}
      <input
        id={inputId}
        className={`ui-input ${className}`.trim()}
        aria-invalid={Boolean(error)}
        {...rest}
      />
      {error && (
        <span style={{ fontSize: "var(--text-xs)", color: "var(--color-danger)" }}>
          {error}
        </span>
      )}
    </div>
  );
};

interface TextareaProps extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  label?: string;
}

export const Textarea: React.FC<TextareaProps> = ({
  label,
  id,
  className = "",
  ...rest
}) => {
  const autoId = useId();
  const areaId = id || autoId;
  return (
    <div className="ui-field">
      {label && (
        <label className="ui-label" htmlFor={areaId}>
          {label}
        </label>
      )}
      <textarea id={areaId} className={`ui-textarea ${className}`.trim()} {...rest} />
    </div>
  );
};
