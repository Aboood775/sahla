export default function Loading() {
  return (
    <div className="flex flex-1 items-center justify-center p-8" role="status" aria-live="polite">
      <div className="size-8 animate-spin rounded-full border-2 border-muted border-t-primary" />
    </div>
  );
}
