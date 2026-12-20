import { useState, type ReactNode } from 'react'
import { ArrowDown, ArrowUp, ChevronDown, Ellipsis, Plus, X } from 'lucide-react'
import { categories, type Category } from '../model'
import {
  belowThirty, constant, editError, sequence,
  type Arithmetic, type Comparison, type Expr, type Instruction, type Predicate, type Property, type Transform,
} from './ast'
import './builder.css'

type Editor<T> = { node: T, change: (next: T) => void }
type Branch = Extract<Instruction, { op: 'IF' }>
const properties: Record<Property, string> = {
  BUILDING_HEIGHT: 'Height', BUILDING_WIDTH: 'Width', BUILDING_DEPTH: 'Depth',
  POSITION_X: 'Position X', POSITION_Z: 'Position Z', BUILDING_ROTATION: 'Rotation',
}
const arithmetic: Record<Arithmetic, string> = { ADD: '+', SUBTRACT: '−', MULTIPLY: '×', DIVIDE: '÷' }
const comparison: Record<Comparison, string> = { LESS_THAN: '<', GREATER_THAN: '>', EQUAL_TO: '=' }
const operations: Record<Transform['op'], string> = {
  SET_HEIGHT: 'Set height', SET_WIDTH: 'Set width', SET_DEPTH: 'Set depth',
  MOVE: 'Move', SET_POSITION: 'Set position', ROTATE: 'Rotate', SCALE: 'Scale all dimensions',
  SET_COLOR: 'Set colour',
}

function options(entries: Record<string, string>) {
  return Object.entries(entries).map(([value, label]) => <option key={value} value={value}>{label}</option>)
}

function Choice({ label, value, children, pick, extra = '' }: {
  label: string, value: string, children: ReactNode, pick: (key: string) => void, extra?: string
}) {
  return <span className={'rb-choice ' + extra} title={label}>
    <select aria-label={label} value={value} onChange={e => pick(e.target.value)}>{children}</select>
    <ChevronDown aria-hidden size={13}/>
  </span>
}

function NumberField({ value, label, change }: { value: number, label: string, change: (n: number) => void }) {
  // valueAsNumber is NaN during a partial entry. Pass it to the live draft
  // so validation immediately disables execution of the previous value.
  return <input aria-label={label} type="number" step="any" min={-1e6} max={1e6} required
    value={Number.isFinite(value) ? value : ''} onFocus={e => e.target.select()}
    onChange={e => change(e.target.valueAsNumber)}
    onKeyDown={e => { if (e.key === 'Enter') e.currentTarget.blur() }}/>
}

function Pair({ left, middle, right, stacked }: {
  left: ReactNode, middle: ReactNode, right: ReactNode, stacked: boolean,
}) {
  return <div className={stacked ? 'rb-pair rb-stack' : 'rb-pair'}>
    {left}{middle}{right}
  </div>
}

// Each operand can itself be an expression. Only expand into extra rows
// when a nested calculation needs the full width of the inspector.
export function Expression({ node, change, label, asType }: Editor<Expr> & { label: string, asType?: () => void }) {
  if ('left' in node) {
    const middle = <Choice label={label + ' operator'} value={node.op} extra="rb-op"
      pick={key => {
        if (key === 'left' || key === 'right') change(node[key])
        else change({ ...node, op: key as Arithmetic })
      }}>
      {options(arithmetic)}
      <optgroup label="Simplify">
        <option value="left">Keep left</option><option value="right">Keep right</option>
      </optgroup>
    </Choice>
    return <Pair stacked={'left' in node.left || 'left' in node.right} middle={middle}
      left={<Expression label={label + ' left'} node={node.left} change={left => change({ ...node, left })}/>}
      right={<Expression label={label + ' right'} node={node.right} change={right => change({ ...node, right })}/>}/>
  }
  const number = node.op === 'CONSTANT'
  const source = <Choice value={node.op} label={label + ' source'} extra={number ? 'rb-source' : ''}
    pick={key => {
      if (key === 'BUILDING_TYPE_IS') asType?.()
      else if (key === 'CONSTANT') change(constant(0))
      else if (key in arithmetic) {
        change({ op: key as Arithmetic, left: node, right: constant(2) })
      } else change({ op: key as Property })
    }}>
    <option value="CONSTANT">Number</option>
    <optgroup label="Building">
      {options(properties)}
      {asType && <option value="BUILDING_TYPE_IS">Building type</option>}
    </optgroup>
    <optgroup label="Calculate">
      {options({ ADD: '+ Add', SUBTRACT: '− Subtract', MULTIPLY: '× Multiply', DIVIDE: '÷ Divide' })}
    </optgroup>
  </Choice>
  if (!number) return source
  return <div className="rb-literal">
    <NumberField label={label + ' number'} value={node.value} change={n => change(constant(n))}/>
    {source}
  </div>
}

const typeCheck = (): Predicate => ({ op: 'BUILDING_TYPE_IS', category: 'Commercial' })
const negate = (p: Predicate): Predicate => p.op === 'NOT' ? p.condition : { op: 'NOT', condition: p }
function combine(p: Predicate, op: 'AND' | 'OR'): Predicate {
  return { op, left: p, right: p.op === 'BUILDING_TYPE_IS' ? belowThirty() : typeCheck() }
}

function Test({ node, change, remove }: Editor<Predicate> & { remove?: () => void }) {
  const menu = remove && <span title="Edit this condition" className="rb-more">
    <select value="" aria-label="Edit this condition" onChange={e => {
      const action = e.target.value
      if (action === 'remove') remove()
      else if (action === 'NOT') change(negate(node))
      else change(combine(node, action as 'AND' | 'OR'))
    }}>
      <option disabled value="">Condition</option>
      <option value="AND">Add AND</option><option value="OR">Add OR</option>
      <option value="NOT">{node.op === 'NOT' ? 'Remove NOT' : 'Add NOT'}</option>
      <option value="remove">Remove condition</option>
    </select>
    <Ellipsis size={15} aria-hidden/>
  </span>
  if (node.op === 'NOT') {
    return <div className="rb-negated">
      <div className="rb-clause">
        <button type="button" title="Remove NOT" onClick={() => change(node.condition)}>NOT <X size={11}/></button>
        {menu}
      </div>
      <Test node={node.condition} change={condition => change({ op: 'NOT', condition })}/>
    </div>
  }
  if (node.op === 'AND' || node.op === 'OR') {
    return <div className="rb-group">
      <Test node={node.left} change={left => change({ ...node, left })} remove={() => change(node.right)}/>
      <div className="rb-clause">
        <Choice label="Logical operator" value={node.op} extra="rb-logic"
          pick={key => change({ ...node, op: key as 'AND' | 'OR' })}>
          <option>AND</option><option>OR</option>
        </Choice>
        {menu}
      </div>
      <Test node={node.right} change={right => change({ ...node, right })} remove={() => change(node.left)}/>
    </div>
  }
  let body: ReactNode
  if (node.op === 'BUILDING_TYPE_IS') {
    body = <div className="rb-type">
      <Choice label="Condition property" value={node.op} pick={key =>
        change({ op: 'LESS_THAN', left: { op: key as Property }, right: constant(30) })}>
        <option value={node.op}>Building type</option>{options(properties)}
      </Choice>
      <span>is</span>
      <Choice label="Building type" value={node.category}
        pick={category => change({ ...node, category: category as Category })}>
        {categories.map(category => <option key={category}>{category}</option>)}
      </Choice>
    </div>
  } else {
    body = <Pair stacked={'left' in node.left || 'left' in node.right}
      left={<Expression node={node.left} label="Condition left" change={left => change({ ...node, left })}
        asType={() => change(typeCheck())}/>}
      middle={<Choice label="Comparison" value={node.op} extra="rb-op"
        pick={key => change({ ...node, op: key as Comparison })}>{options(comparison)}</Choice>}
      right={<Expression node={node.right} label="Condition right" change={right => change({ ...node, right })}/>}/>
  }
  return menu ? <div className="rb-clause">{body}{menu}</div> : body
}

function blank(op: Transform['op']): Transform {
  switch (op) {
    case 'MOVE': return { op, x: constant(5), z: constant(0) }
    case 'SET_POSITION': return { op, x: constant(0), z: constant(0) }
    case 'SET_COLOR': return { op, color: '#328b97' }
    case 'SCALE': return { op, value: constant(1.2) }
    case 'ROTATE': return { op, value: constant(45) }
    default: return { op, value: constant(op === 'SET_HEIGHT' ? 30 : 20) }
  }
}

function Parameters({ node, change }: Editor<Transform>) {
  if (node.op === 'SET_COLOR') {
    return <label className="rb-colour">
      <input type="color" aria-label="Building colour" value={node.color}
        onChange={e => change({ ...node, color: e.target.value })}/>
      {node.color.toUpperCase()}<ChevronDown size={13}/>
    </label>
  }
  if ('x' in node) {
    return <>{(['x', 'z'] as const).map(axis =>
      <div key={axis} className="rb-input">
        <span className={'rb-' + axis}>{node.op === 'MOVE' ? 'Δ' : ''}{axis.toUpperCase()}</span>
        <Expression node={node[axis]} label={operations[node.op] + ' ' + axis.toUpperCase()}
          change={next => change({ ...node, [axis]: next })}/>
        <span>m</span>
      </div>)}</>
  }
  return <div className="rb-input">
    <Expression node={node.value} label={operations[node.op]} change={value => change({ ...node, value })}/>
    <span>{node.op === 'ROTATE' ? '°' : node.op === 'SCALE' ? '×' : 'm'}</span>
  </div>
}

function Steps({ node, change, title, remove }: Editor<Instruction> & { title: string, remove?: () => void }) {
  const steps = node.op === 'SEQUENCE' ? node.steps : [node]
  function replace(index: number, next: Instruction) {
    if (node.op !== 'SEQUENCE') return change(next)
    change(sequence(...steps.map((item, i) => index === i ? next : item)))
  }
  function move(from: number, to: number) {
    const next = steps.slice()
    next.splice(to, 0, next.splice(from, 1)[0])
    change(sequence(...next))
  }
  return <div className="rb-steps">
    <div className="rb-heading">
      <h3>{title}</h3>
      <button type="button" className="rb-link" onClick={() => change(sequence(...steps, blank('MOVE')))}>
        <Plus size={14}/>Add step
      </button>
      {remove && <button type="button" title="Remove otherwise" aria-label="Remove otherwise"
        onClick={remove}><X size={14}/></button>}
    </div>
    {steps.map((step, index) => {
      const update = (next: Instruction) => replace(index, next)
      const number = index + 1
      return <div className="rb-step" key={index} role="group" aria-label={'Step ' + number}>
        <div className="rb-row">
          <span className="rb-index">{String(number).padStart(2, '0')}</span>
          <Choice label={'Operation ' + number} value={step.op} pick={op => {
            if (op === 'IF') update({ op, condition: belowThirty(), then: step })
            else update(blank(op as Transform['op']))
          }}>
            {options(operations)}
            <option value="IF">If condition</option>
            {step.op === 'SEQUENCE' && <option value="SEQUENCE">Sequence</option>}
          </Choice>
          {steps.length > 1 && <>
            <button type="button" aria-label={'Move step ' + number + ' up'} title="Move step up"
              disabled={!index} onClick={() => move(index, index - 1)}><ArrowUp size={14}/></button>
            <button type="button" aria-label={'Move step ' + number + ' down'} title="Move step down"
              disabled={number === steps.length} onClick={() => move(index, index + 1)}><ArrowDown size={14}/></button>
            <button type="button" aria-label={'Remove step ' + number} title="Remove step"
              onClick={() => change(sequence(...steps.filter((_, i) => i !== index)))}><X size={14}/></button>
          </>}
        </div>
        {step.op === 'IF' || step.op === 'SEQUENCE'
          ? <div className="rb-nested"><Block node={step} change={update}/></div>
          : <Parameters node={step} change={update}/>}
      </div>
    })}
  </div>
}

function Block({ node, change }: Editor<Instruction>) {
  const branch: Branch | undefined = node.op === 'IF' ? node : undefined
  const condition = branch?.condition
  return <>
    <div className="rb-heading">
      <h3>Condition</h3>
      {branch && condition && <>
        {(['AND', 'OR'] as const).map(op =>
          <button type="button" key={op} aria-label={'Add ' + op}
            onClick={() => change({ ...branch, condition: combine(condition, op) })}>
            <Plus size={12}/>{op}
          </button>)}
        <button type="button" aria-pressed={condition.op === 'NOT'}
          onClick={() => change({ ...branch, condition: negate(condition) })}>NOT</button>
      </>}
      <button type="button" className="rb-switch" role="switch" aria-checked={!!branch}
        aria-label="Enable condition" disabled={!!branch?.otherwise}
        title={branch?.otherwise ? 'Remove Otherwise before disabling the condition' : 'Enable condition'}
        onClick={() => change(branch ? branch.then : { op: 'IF', condition: belowThirty(), then: node })}/>
    </div>
    {branch && <Test node={branch.condition} change={next => change({ ...branch, condition: next })}/>}
    <Steps node={branch ? branch.then : node} title={branch ? 'Then' : 'Operations'}
      change={next => change(branch ? { ...branch, then: next } : next)}/>
    {branch && (branch.otherwise
      ? <Steps node={branch.otherwise} title="Otherwise" change={otherwise => change({ ...branch, otherwise })}
          remove={() => change({ op: 'IF', condition: branch.condition, then: branch.then })}/>
      : <button type="button" className="rb-else"
          onClick={() => change({ ...branch, otherwise: sequence(blank('MOVE')) })}>
          <Plus size={13}/>Otherwise
        </button>)}
  </>
}

export function Builder({ program, onChange }: { program: Instruction, onChange: (p: Instruction) => void }) {
  const [issue, setIssue] = useState<{ program: Instruction, error: string } | null>(null)
  function change(next: Instruction) {
    const error = editError(next, false)
    setIssue(error ? { program, error } : null)
    if (!error) onChange(next)
  }
  return <div className="rule-builder" onKeyDown={e => e.stopPropagation()}>
    <Block node={program} change={change}/>
    {issue?.program === program && <p role="alert">{issue.error}</p>}
  </div>
}
