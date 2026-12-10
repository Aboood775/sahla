import { AuthPage } from "../auth-page";

export default async function SignupPage({ params }: PageProps<"/[lang]/signup">) {
  const { lang } = await params;
  return <AuthPage lang={lang} mode="signup" />;
}
