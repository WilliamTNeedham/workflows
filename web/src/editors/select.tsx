/// docs/web/editors/select.md
import { Fragment, useEffect, useId, useMemo, useRef, useState, type KeyboardEvent, type RefObject } from "react";
import { Svg } from "../components/glyph";
import { Icon } from "./controls";
import { Popover } from "./popover";

export interface Option {
  value: string;
  label: string;
  svg?: string;
  detail?: string;
  group?: string;
}

const SEARCH_THRESHOLD = 12;

function matches(option: Option, needle: string): boolean {
  return needle === "" || option.label.toLowerCase().includes(needle) || option.value.toLowerCase().includes(needle);
}

interface OptionListProps {
  id: string;
  options: Option[];
  active: number;
  selected: string;
  onPick: (value: string) => void;
  onHover: (index: number) => void;
  empty: string;
}

function OptionList({ id, options, active, selected, onPick, onHover, empty }: OptionListProps) {
  const list = useRef<HTMLDivElement>(null);
  useEffect(() => {
    list.current?.querySelector<HTMLElement>("[data-active='true']")?.scrollIntoView({ block: "nearest" });
  }, [active, options]);
  return (
    <div ref={list} id={id} className="option-list" role="listbox">
      {options.length === 0 ? <div className="option-empty">{empty}</div> : null}
      {options.map((option, index) => (
        <Fragment key={option.value + "\u0000" + index}>
          {option.group !== undefined && option.group !== options[index - 1]?.group ? (
            <div className="option-group" role="presentation">
              {option.group}
            </div>
          ) : null}
          <div
            id={id + "-" + index}
            role="option"
            aria-selected={option.value === selected}
            data-active={index === active}
            className="option"
            onPointerMove={() => onHover(index)}
            onPointerDown={(event) => event.preventDefault()}
            onClick={() => onPick(option.value)}
          >
            <span className="option-check">{option.value === selected ? <Icon name="checkMark" /> : null}</span>
            {option.svg !== undefined ? <Svg svg={option.svg} className="option-icon" /> : null}
            <span className="option-label">{option.label}</span>
            {option.detail !== undefined ? <span className="option-detail">{option.detail}</span> : null}
          </div>
        </Fragment>
      ))}
    </div>
  );
}

export interface SelectProps {
  value: string;
  options: Option[];
  onChange: (value: string) => void;
  label: string;
  placeholder?: string;
  className?: string;
  searchable?: boolean;
  disabled?: boolean;
}

export function Select({ value, options, onChange, label, placeholder = "", className, searchable, disabled }: SelectProps) {
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  const known = options.some((option) => option.value === value);
  const shown = known ? options.find((option) => option.value === value) : undefined;
  const all = useMemo(() => (known || value === "" ? options : [{ value, label: value }, ...options]), [options, value, known]);
  const classes = ["select"];
  if (className) classes.push(className);
  const show = shown ?? (value === "" ? undefined : { value, label: value });
  return (
    <>
      <button
        ref={trigger}
        type="button"
        className={classes.join(" ")}
        role="combobox"
        aria-label={label}
        aria-haspopup="listbox"
        aria-expanded={open}
        disabled={disabled}
        onClick={() => setOpen(!open)}
        onKeyDown={(event) => {
          if (event.key === "ArrowDown" || event.key === "ArrowUp") {
            event.preventDefault();
            setOpen(true);
          }
        }}
      >
        {show?.svg !== undefined ? <Svg svg={show.svg} className="select-icon" /> : null}
        <span className={show === undefined ? "select-value placeholder" : "select-value"}>{show?.label ?? placeholder}</span>
        <Icon name="chevronDown" className="select-arrow" />
      </button>
      {open ? (
        <SelectList
          anchor={trigger}
          label={label}
          value={value}
          options={all}
          searchable={searchable ?? all.length > SEARCH_THRESHOLD}
          onClose={() => setOpen(false)}
          onPick={(next) => {
            setOpen(false);
            if (next !== value) onChange(next);
          }}
        />
      ) : null}
    </>
  );
}

export interface SelectListProps {
  anchor: RefObject<HTMLElement | null>;
  label: string;
  value: string;
  options: Option[];
  searchable: boolean;
  onClose: () => void;
  onPick: (value: string) => void;
}

export function SelectList({ anchor, label, value, options, searchable, onClose, onPick }: SelectListProps) {
  const id = useId();
  const [needle, setNeedle] = useState("");
  const shown = useMemo(() => options.filter((option) => matches(option, needle.trim().toLowerCase())), [options, needle]);
  const [active, setActive] = useState(() => Math.max(0, options.findIndex((option) => option.value === value)));
  const box = useRef<HTMLDivElement>(null);
  const search = useRef<HTMLInputElement>(null);
  useEffect(() => {
    (search.current ?? box.current)?.focus({ preventScroll: true });
  }, []);
  useEffect(() => {
    setActive(needle === "" ? Math.max(0, shown.findIndex((option) => option.value === value)) : 0);
  }, [needle]);
  const keys = (event: KeyboardEvent) => {
    const last = shown.length - 1;
    switch (event.key) {
      case "ArrowDown":
        event.preventDefault();
        setActive((current) => Math.min(last, current + 1));
        break;
      case "ArrowUp":
        event.preventDefault();
        setActive((current) => Math.max(0, current - 1));
        break;
      case "Home":
        if (!searchable) {
          event.preventDefault();
          setActive(0);
        }
        break;
      case "End":
        if (!searchable) {
          event.preventDefault();
          setActive(last);
        }
        break;
      case "Enter":
        event.preventDefault();
        if (shown[active] !== undefined) onPick(shown[active].value);
        break;
      case " ":
        if (!searchable) {
          event.preventDefault();
          if (shown[active] !== undefined) onPick(shown[active].value);
        }
        break;
      case "Tab":
        onClose();
        break;
      default:
        if (!searchable && event.key.length === 1) {
          const from = shown.findIndex((option, index) => index > active && option.label.toLowerCase().startsWith(event.key.toLowerCase()));
          const wrap = shown.findIndex((option) => option.label.toLowerCase().startsWith(event.key.toLowerCase()));
          const next = from >= 0 ? from : wrap;
          if (next >= 0) setActive(next);
        }
    }
  };
  return (
    <Popover anchor={anchor} matchWidth label={label} role="presentation" className="select-popover" grab="none" onClose={onClose}>
      <div ref={box} className="select-body" tabIndex={-1} onKeyDown={keys} aria-activedescendant={id + "-" + active}>
        {searchable ? (
          <div className="select-search">
            <Icon name="search" />
            <input ref={search} type="text" aria-label={"Search " + label} placeholder="Search" spellCheck={false} value={needle} onChange={(event) => setNeedle(event.target.value)} />
          </div>
        ) : null}
        <OptionList id={id} options={shown} active={active} selected={value} onPick={onPick} onHover={setActive} empty="Nothing matches" />
      </div>
    </Popover>
  );
}

export interface ComboBoxProps {
  value: string;
  suggestions: string[];
  onChange: (value: string) => void;
  label: string;
  placeholder?: string;
  className?: string;
  mono?: boolean;
}

export function ComboBox({ value, suggestions, onChange, label, placeholder, className, mono }: ComboBoxProps) {
  const [open, setOpen] = useState(false);
  const [needle, setNeedle] = useState<string | null>(null);
  const box = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const id = useId();
  const options = useMemo<Option[]>(() => {
    const filter = (needle ?? "").trim().toLowerCase();
    return suggestions.filter((text) => filter === "" || text.toLowerCase().includes(filter)).map((text) => ({ value: text, label: text }));
  }, [suggestions, needle]);
  const [active, setActive] = useState(0);
  const [steered, setSteered] = useState(false);
  useEffect(() => setActive(0), [options]);
  const pick = (next: string) => {
    onChange(next);
    setOpen(false);
    setNeedle(null);
  };
  const classes = ["combo"];
  if (className) classes.push(className);
  return (
    <div ref={box} className={classes.join(" ")}>
      <input
        ref={input}
        type="text"
        role="combobox"
        aria-label={label}
        aria-autocomplete="list"
        aria-expanded={open}
        aria-controls={open ? id : undefined}
        aria-activedescendant={open && options.length > 0 ? id + "-" + active : undefined}
        spellCheck={false}
        autoComplete="off"
        className={mono ? "field-input mono" : "field-input"}
        placeholder={placeholder}
        value={value}
        onChange={(event) => {
          onChange(event.target.value);
          setNeedle(event.target.value);
          setSteered(false);
          setOpen(true);
        }}
        onKeyDown={(event) => {
          if (event.key === "ArrowDown") {
            event.preventDefault();
            if (!open) {
              setNeedle(null);
              setOpen(true);
            } else {
              setSteered(true);
              setActive((current) => Math.min(options.length - 1, current + 1));
            }
          } else if (event.key === "ArrowUp" && open) {
            event.preventDefault();
            setSteered(true);
            setActive((current) => Math.max(0, current - 1));
          } else if (event.key === "Enter" && open && steered && options[active] !== undefined) {
            event.preventDefault();
            setSteered(false);
            pick(options[active].value);
          } else if (event.key === "Enter" && open) {
            setOpen(false);
          }
        }}
      />
      <button
        type="button"
        tabIndex={-1}
        className="combo-toggle"
        aria-label={"Show " + label + " suggestions"}
        onClick={() => {
          setNeedle(null);
          setOpen(!open);
          input.current?.focus();
        }}
      >
        <Icon name="chevronDown" />
      </button>
      {open && suggestions.length > 0 ? (
        <Popover anchor={box} matchWidth label={label} role="presentation" className="select-popover" grab="none" onClose={() => setOpen(false)}>
          <OptionList id={id} options={options} active={active} selected={value} onPick={pick} onHover={setActive} empty="No matching suggestions" />
        </Popover>
      ) : null}
    </div>
  );
}
