import React from 'react';
import { Code2, LayoutGrid, ShieldCheck } from 'lucide-react';
import { BrandLogo } from '../layout/BrandLogo';

const AUTH_HIGHLIGHTS = [
  {
    title: 'Focused workspace sections',
    desc: 'Switch cleanly across Portfolio, Connected platforms, and Score composition.',
    icon: LayoutGrid,
    badgeClass: 'bg-primary/10 text-primary',
  },
  {
    title: 'Live coding platform sync',
    desc: 'Connect GitHub and LeetCode handles to keep verified metrics current.',
    icon: Code2,
    badgeClass: 'bg-sticker-teal/15 text-sticker-teal',
  },
  {
    title: 'Admin-verified placement rank',
    desc: 'Approved profiles enter public branch rankings and recruiter CSV shortlists.',
    icon: ShieldCheck,
    badgeClass: 'bg-sticker-orange/15 text-sticker-orange',
  },
] as const;

interface AuthWorkspaceLayoutProps {
  eyebrow: string;
  eyebrowDotClass?: string;
  title: React.ReactNode;
  subtitle: string;
  cardTitle: string;
  cardSubtitle: string;
  badgeLabel: string;
  badgeClassName?: string;
  footer: React.ReactNode;
  children: React.ReactNode;
}

/**
 * Shared auth workspace shell pairing Notion paper warmth, sticker accents,
 * and staggered mount motion with the main form card.
 */
export const AuthWorkspaceLayout: React.FC<AuthWorkspaceLayoutProps> = ({
  eyebrow,
  eyebrowDotClass = 'bg-sticker-green',
  title,
  subtitle,
  cardTitle,
  cardSubtitle,
  badgeLabel,
  badgeClassName = 'bg-sticker-sky/20 text-primary-active border-sticker-sky/35',
  footer,
  children,
}) => {
  return (
    <div className="relative overflow-hidden min-h-full flex items-center justify-center py-10 sm:py-14 px-4 sm:px-6 lg:px-8 bg-canvas-soft">
      {/* Subtle Notion-paper ambient color glow */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-24 right-[-6rem] h-[360px] w-[360px] rounded-full bg-sticker-sky/12 blur-3xl"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute bottom-[-4rem] left-12 h-[280px] w-[280px] rounded-full bg-sticker-purple/16 blur-3xl"
      />

      <div className="relative mx-auto w-full max-w-5xl grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-10 items-center">
        {/* Left: Brand context & capability highlights */}
        <div className="lg:col-span-5 space-y-6">
          <div className="hero-enter space-y-3">
            <div className="inline-flex items-center gap-2 rounded-full border border-hairline bg-surface px-3 py-1 text-xs font-medium text-ink-secondary shadow-level-1">
              <span
                className={`h-2 w-2 rounded-full ${eyebrowDotClass}`}
                aria-hidden="true"
              />
              <span>{eyebrow}</span>
            </div>

            <div className="pt-1">
              <BrandLogo />
            </div>

            <h1 className="text-[28px] sm:text-[34px] font-bold tracking-heading-1 leading-[1.12] text-ink text-balance">
              {title}
            </h1>
            <p className="text-[15px] leading-[1.55] text-ink-secondary max-w-[40ch]">
              {subtitle}
            </p>
          </div>

          <div className="hidden sm:grid grid-cols-1 gap-3 hero-enter hero-enter-delay-1">
            {AUTH_HIGHLIGHTS.map((item) => {
              const Icon = item.icon;
              return (
                <div
                  key={item.title}
                  className="card-hover rounded-xl border border-hairline bg-surface p-3.5 flex items-start gap-3"
                >
                  <span
                    className={`inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${item.badgeClass}`}
                  >
                    <Icon className="h-4 w-4" aria-hidden="true" />
                  </span>
                  <div className="min-w-0">
                    <div className="text-[13px] font-semibold text-ink">
                      {item.title}
                    </div>
                    <p className="mt-0.5 text-xs leading-[1.45] text-ink-muted">
                      {item.desc}
                    </p>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Right: Elevated Auth Card */}
        <div className="lg:col-span-7 hero-enter hero-enter-delay-1">
          <div className="rounded-xl border border-hairline bg-surface shadow-level-1 overflow-hidden">
            {/* Signature 4-color Notion sticker accent bar */}
            <div className="grid grid-cols-4 h-1">
              <span className="bg-primary" />
              <span className="bg-sticker-teal" />
              <span className="bg-sticker-orange" />
              <span className="bg-sticker-purple" />
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-hairline px-6 py-4 sm:px-8">
              <div>
                <h2 className="text-[17px] font-semibold tracking-title text-ink">
                  {cardTitle}
                </h2>
                <p className="text-xs text-ink-muted mt-0.5">{cardSubtitle}</p>
              </div>
              <span
                className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${badgeClassName}`}
              >
                {badgeLabel}
              </span>
            </div>

            <div className="p-6 sm:p-8">{children}</div>
          </div>

          <div className="mt-5 text-center text-sm text-ink-muted">{footer}</div>
        </div>
      </div>
    </div>
  );
};
