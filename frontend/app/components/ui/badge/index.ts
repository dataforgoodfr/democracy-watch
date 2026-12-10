import type { VariantProps } from 'class-variance-authority'
import { cva } from 'class-variance-authority'

export { default as Badge } from '@/components/ui/badge/Badge.vue'

export const badgeVariants = cva(
  [
    'group/badge inline-flex w-fit shrink-0 items-center justify-center gap-1 overflow-hidden',
    'border border-transparent transition-all',
    'has-data-[icon=inline-end]:pr-1.5 has-data-[icon=inline-start]:pl-1.5',
    '[&>svg]:pointer-events-none [&>svg]:shrink-0',
    'focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50',
    'aria-invalid:border-destructive aria-invalid:ring-destructive/20 dark:aria-invalid:ring-destructive/40',
    'rounded-md px-2 py-0.5 font-bold uppercase whitespace-nowrap'
  ],
  {
    variants: {
      color: {
        primary: '',
        secondary: '',
        success: '',
        info: '',
        warning: '',
        error: '',
        neutral: ''
      },
      variant: {
        solid: '',
        outline: 'border-current',
        soft: ''
      },
      size: {
        md: 'text-xs leading-5 [&>svg]:size-3!',
        lg: 'text-sm leading-6 [&>svg]:size-4!'
      }
    },
    compoundVariants: [
      {
        color: 'success',
        variant: 'soft',
        class: 'text-dw-succes bg-dw-succes-fond'
      },
      {
        color: 'error',
        variant: 'soft',
        class: 'text-dw-erreur bg-dw-erreur-fond'
      },
      {
        color: 'neutral',
        variant: 'soft',
        class: 'text-dw-secondary-foreground bg-dw-neutral-fond'
      },
      {
        color: 'secondary',
        variant: 'soft',
        class: 'text-dw-fond-action bg-dw-marque-accent'
      },
      {
        color: 'warning',
        variant: 'soft',
        class: 'text-dw-avertissement bg-dw-avertissement-fond'
      },
      { color: 'info', variant: 'soft', class: 'text-dw-info bg-dw-info/10' },
      {
        color: 'primary',
        variant: 'soft',
        class: 'text-primary bg-primary/10'
      },
      {
        color: 'primary',
        variant: 'solid',
        class: 'bg-primary text-primary-foreground'
      },
      { color: 'error', variant: 'outline', class: 'text-dw-erreur' }
    ],
    defaultVariants: {
      color: 'neutral',
      variant: 'soft',
      size: 'md'
    }
  }
)

export type BadgeVariants = VariantProps<typeof badgeVariants>
