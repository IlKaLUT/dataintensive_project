export default function Field({ label, error, id, ...inputProps }) {
  return (
    <div className="field">
      <label className="field__label" htmlFor={id}>
        {label}
      </label>
      <input id={id} className={error ? 'input input--invalid' : 'input'} {...inputProps} />
      {error && <span className="field__error">{error}</span>}
    </div>
  )
}
