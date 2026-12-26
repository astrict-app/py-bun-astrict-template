import type { VariantProps } from 'class-variance-authority'
import { cva } from 'class-variance-authority'

export { default as Badge } from './Badge.vue'

/** A status in words. The color only supports the word. */
export const badgeVariants = cva(
  'inline-flex w-fit items-center gap-1 whitespace-nowrap rounded-sm px-2 py-0.5 text-xs font-medium [&_svg]:size-3.5 [&_svg]:shrink-0',
  {
    variants: {
      variant: {
        neutral: 'bg-secondary text-secondary-foreground',
        success: 'bg-success-surface text-success',
        warning: 'bg-warning-surface text-warning',
        destructive: 'bg-destructive text-destructive-foreground',
        outline: 'border border-input text-foreground',
      },
    },
    defaultVariants: { variant: 'neutral' },
  },
)

export type BadgeVariants = VariantProps<typeof badgeVariants>
