export function choose(message: string, choices: string[]): Promise<number> {
  return new Promise(resolve => {
    const previous = document.activeElement as HTMLElement | null
    const dialog = document.createElement('dialog')
    dialog.className = 'task-dialog'
    dialog.setAttribute('aria-label', message)
    const text = document.createElement('p'); text.textContent = message
    dialog.append(text)
    const actions = document.createElement('div'); actions.className = 'form-actions'
    const finish = (index: number) => { dialog.close(); dialog.remove(); previous?.focus(); resolve(index) }
    choices.forEach((label, index) => { const button = document.createElement('button'); button.className = 'button button-quiet'; button.textContent = label; button.onclick = () => finish(index); actions.append(button) })
    dialog.append(actions); dialog.oncancel = event => { event.preventDefault(); finish(0) }
    document.body.append(dialog); dialog.showModal()
  })
}
