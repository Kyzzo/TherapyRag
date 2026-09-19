// TODO (Frontend): POST /auth/login, then route by role (therapist/admin -> /patients, patient -> /portal).
export default function Login() {
  return (
    <section>
      <h1>Sign in</h1>
      <form onSubmit={(e) => e.preventDefault()}>
        <label>
          Email <input type="email" name="email" autoComplete="username" />
        </label>
        <label>
          Password <input type="password" name="password" autoComplete="current-password" />
        </label>
        <button type="submit">Sign in</button>
      </form>
    </section>
  );
}
