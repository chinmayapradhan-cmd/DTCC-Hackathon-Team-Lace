import { ButtonHTMLAttributes, ReactNode } from "react";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  children: ReactNode;
  variant?: "primary" | "secondary" | "outline" | "ghost" | "danger";
  size?: "sm" | "md" | "lg";
}

const variantStyles: Record<string, string> = {
  primary: "bg-teal-600 text-white hover:bg-teal-700 active:bg-teal-800 border border-teal-600 shadow-sm hover:shadow-md",
  secondary: "bg-gray-800 text-white hover:bg-gray-900 active:bg-gray-950 border border-gray-700 shadow-sm hover:shadow-md",
  outline: "bg-white text-gray-700 hover:bg-gray-50 active:bg-gray-100 border border-gray-300 hover:border-gray-400",
  ghost: "bg-transparent text-gray-600 hover:bg-gray-100 active:bg-gray-200 border border-transparent",
  danger: "bg-red-600 text-white hover:bg-red-700 active:bg-red-800 border border-red-600 shadow-sm hover:shadow-md",
};

const sizeStyles: Record<string, string> = {
  sm: "px-3 py-1.5 text-xs",
  md: "px-4 py-2 text-sm",
  lg: "px-5 py-2.5 text-sm",
};

export default function Button({
  children,
  variant = "primary",
  size = "md",
  className = "",
  disabled,
  ...props
}: ButtonProps) {
  return (
    <button
      className={`inline-flex items-center justify-center gap-2 rounded-lg font-medium transition-all duration-200 focus:outline-none focus-visible:ring-2 focus-visible:ring-teal-500/50 focus-visible:ring-offset-2 disabled:pointer-events-none disabled:cursor-not-allowed disabled:opacity-40 disabled:shadow-none ${variantStyles[variant]} ${sizeStyles[size]} ${className}`}
      disabled={disabled}
      aria-disabled={disabled || undefined}
      {...props}
    >
      {children}
    </button>
  );
}
