import type { ReactNode, SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & { size?: number };

function Icon({ size = 16, children, ...rest }: IconProps & { children: ReactNode }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="square"
      strokeLinejoin="miter"
      aria-hidden="true"
      focusable="false"
      {...rest}
    >
      {children}
    </svg>
  );
}

export const PlusIcon = (p: IconProps) => <Icon {...p}><path d="M12 5v14M5 12h14" /></Icon>;
export const SearchIcon = (p: IconProps) => <Icon {...p}><circle cx="10.5" cy="10.5" r="6" /><path d="m15 15 5 5" /></Icon>;
export const RefreshIcon = (p: IconProps) => <Icon {...p}><path d="M19 12a7 7 0 1 1-2.1-5" /><path d="M19 4v4h-4" /></Icon>;
export const TrashIcon = (p: IconProps) => <Icon {...p}><path d="M4 7h16M9 7V4h6v3M6.5 7l1 13h9l1-13" /></Icon>;
export const ArrowLeftIcon = (p: IconProps) => <Icon {...p}><path d="M20 12H5M11 6l-6 6 6 6" /></Icon>;
export const CheckIcon = (p: IconProps) => <Icon {...p}><path d="m5 12.5 4.5 4.5L19 7.5" /></Icon>;
export const AlertIcon = (p: IconProps) => <Icon {...p}><path d="M12 3.5 2.5 20h19z" /><path d="M12 10v4.5M12 17v.5" /></Icon>;
export const CloseIcon = (p: IconProps) => <Icon {...p}><path d="M6 6l12 12M18 6 6 18" /></Icon>;
export const ChevronDownIcon = (p: IconProps) => <Icon {...p}><path d="m7 10 5 5 5-5" /></Icon>;
