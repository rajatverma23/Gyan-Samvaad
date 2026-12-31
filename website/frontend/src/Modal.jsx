import { useEffect, useId, useRef } from 'react'

/** A dialog over the page. Escape, the close button and a click outside all close it. */
export default function Modal({ title, closeLabel, onClose, className = '', children }) {
  const dialog = useRef(null)
  const heading = useId()

  useEffect(() => {
    const element = dialog.current
    if (element.showModal) element.showModal()
    else element.setAttribute('open', '') // environments without modal dialogs
    return () => element.close?.()
  }, [])

  return (
    <dialog
      ref={dialog}
      className={`modal ${className}`}
      aria-labelledby={heading}
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
      onClick={(event) => event.target === dialog.current && onClose()}
    >
      <div className="modal-body">
        <div className="modal-head">
          <h2 id={heading}>{title}</h2>
          <button type="button" className="icon" onClick={onClose} aria-label={closeLabel}>
            ✕
          </button>
        </div>
        {children}
      </div>
    </dialog>
  )
}
