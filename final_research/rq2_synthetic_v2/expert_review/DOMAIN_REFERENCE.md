# Domain Reference

> This reference is the adjudicated hard-prerequisite domain model frozen for this study. Candidate path-generation identities remain hidden.

Only the 29 frozen `prerequisite` relations are shown. Descriptive
supports relations are intentionally excluded from hard-order judgment.

| Edge | Prerequisite | Dependent concept | Frozen rationale |
| --- | --- | --- | --- |
| P001 | C01 - HTML document structure | C02 - Semantic elements | Understanding the HTML document hierarchy is needed to place semantic landmarks in valid structural regions. |
| P002 | C01 - HTML document structure | C03 - Forms & input types | A valid HTML document structure provides the containers and nesting rules within which forms are authored. |
| P003 | C01 - HTML document structure | C05 - Metadata & SEO basics | Distinguishing the document head from its body is necessary before placing and interpreting metadata correctly. |
| P004 | C01 - HTML document structure | C06 - HTML validation | HTML validation findings can only be interpreted reliably after understanding required elements and valid nesting. |
| P005 | C02 - Semantic elements | C04 - Accessibility basics | Semantic landmarks, headings, and meaningful elements provide the structural basis for accessible page interpretation. |
| P006 | C03 - Forms & input types | C04 - Accessibility basics | Accessible forms depend on understanding controls, input types, labels, and their relationships before applying accessibility rules. |
| P007 | C07 - Box model | C08 - Display & positioning | Display and positioning behavior depends on how content, padding, borders, and dimensions form each element box. |
| P008 | C07 - Box model | C09 - Flexbox | Flex item sizing and spacing are computed from element boxes, so box-model reasoning precedes flex layout behavior. |
| P009 | C07 - Box model | C10 - Grid layout | Grid tracks contain and size element boxes, making box-model dimensions necessary for predicting grid layout. |
| P010 | C07 - Box model | C13 - CSS units & sizing | CSS units express box dimensions and spacing, so learners need the box model to interpret sizing effects. |
| P011 | C08 - Display & positioning | C09 - Flexbox | Flexbox creates a display formatting context, requiring prior understanding of display modes and normal element flow. |
| P012 | C08 - Display & positioning | C10 - Grid layout | Grid is selected through display behavior and replaces normal flow with a grid formatting context. |
| P013 | C09 - Flexbox | C11 - Responsive design | Responsive layouts commonly require flex items to reflow, wrap, and realign across available viewport widths. |
| P014 | C10 - Grid layout | C11 - Responsive design | Responsive layouts use adaptable grid tracks and placement rules to reorganize content across viewport widths. |
| P017 | C14 - Variables & scope | C16 - Control flow | Conditions and loops read and update scoped variables, so binding and visibility rules precede control-flow reasoning. |
| P018 | C14 - Variables & scope | C18 - Arrays & objects | Arrays and objects are created, referenced, and mutated through variable bindings governed by scope. |
| P019 | C15 - Data types & coercion | C16 - Control flow | Branching and loop conditions depend on comparisons, truthiness, and coercion of JavaScript values. |
| P020 | C16 - Control flow | C17 - Functions & closures | Reasoning about function execution requires following statements, branches, and iteration within function bodies. |
| P021 | C16 - Control flow | C19 - Error handling | Error handling changes normal execution paths through throwing, catching, recovery, and finally behavior. |
| P022 | C17 - Functions & closures | C20 - Modular JavaScript | JavaScript modules organize exported functions and encapsulated state, requiring function and scope behavior first. |
| P023 | C18 - Arrays & objects | C22 - DOM manipulation | DOM APIs expose nodes, collections, and configuration values as objects and array-like structures that must be manipulated safely. |
| P024 | C21 - DOM tree & traversal | C22 - DOM manipulation | A learner must locate and traverse target nodes in the DOM tree before changing their content, attributes, or structure. |
| P025 | C22 - DOM manipulation | C23 - Events & propagation | Browser events are registered on and propagated through DOM nodes, so node access and manipulation provide the operating context. |
| P026 | C22 - DOM manipulation | C24 - Browser APIs basics | Working with document objects establishes the object-and-method interaction pattern used by broader browser APIs. |
| P028 | C25 - Call stack & event loop | C26 - Promises | Promise callbacks are scheduled through the event loop and microtask queue, so scheduling order is needed to predict settlement behavior. |
| P029 | C17 - Functions & closures | C25 - Call stack & event loop | Event-loop tasks and callbacks are functions whose invocation timing and captured context must be understood. |
| P030 | C26 - Promises | C27 - async/await | Async and await are syntax over promise creation, settlement, chaining, and rejection semantics. |
| P031 | C27 - async/await | C28 - Fetch API | Fetch returns promises, and async-await provides the selected experimental pattern for consuming its asynchronous result. |
| P032 | C19 - Error handling | C28 - Fetch API | Robust Fetch usage requires handling rejected promises, malformed responses, and application-level HTTP failures. |
