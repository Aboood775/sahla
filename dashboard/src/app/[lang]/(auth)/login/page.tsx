import { AuthPage } from "../auth-page";

export default async function LoginPage({ params }: PageProps<"/[lang]/login">) {
  const { lang } = await params;
  return <AuthPage lang={lang} mode="login" />;
}
