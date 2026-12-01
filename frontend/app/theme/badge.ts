import type { ThemeUI } from '@/theme'

export default {
  slots: {
    base: 'font-bold uppercase whitespace-nowrap px-2 py-0.5 leading-5'
  },
  variants: {
    size: {
      md: {
        leadingIcon: 'w-3 h-3 mr-1'
      },
      lg: {
        base: 'leading-6',
        leadingIcon: 'w-4 h-4 mr-1'
      }
    }
  },
  compoundVariants: [
    {
      color: ['success', 'error', 'neutral', 'secondary', 'primary', 'warning', 'info'],
      variant: ['outline', 'soft', 'solid'],
      class: 'gap-0'
    },
    {
      color: 'success',
      variant: 'soft',
      class: 'text-dw-action text-dw-success bg-dw-succes-fond'
    },
    {
      color: 'error',
      variant: 'soft',
      class: 'text-dw-erreur bg-dw-erreur-fond'
    },
    {
      color: 'neutral',
      variant: 'soft',
      class: 'bg-dw-neutral-fond'
    },
    {
      color: 'secondary',
      variant: 'soft',
      class: 'text-dw-action bg-secondary'
    },
    {
      color: 'info',
      variant: 'soft',
      class: 'text-dw-info'
    },
    {
      color: 'warning',
      variant: 'soft',
      class: 'text-dw-avertissement bg-dw-avertissement-fond'
    }
  ],
  defaultVariants: {
    color: 'neutral',
    variant: 'soft',
  }
} satisfies ThemeUI['badge']
