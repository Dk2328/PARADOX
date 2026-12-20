# Ranking features

Schema `paradox.features.v1` defines 61 numeric columns. The `NAMES` tuple in [features.py](features.py) fixes their order. The dataset generator and interactive ranker both call `matrix(actions, programs)`. Rows keep the caller's candidate order. A change to feature definitions requires a new schema version, regenerated datasets and retraining.

The extractor reads validated program syntax and the current task's observed before and after values. It has no access to the intended program, task family, train/test split, held-out examples, behavioral labels, execution traces, candidate results or symbolic rank. All statistics live for one call. Candidate ranking can suggest which program to execute first. Full symbolic verification still determines eligibility.

## Program structure · 21 columns

| Columns | Definition and purpose |
| --- | --- |
| `nodes`, `depth`, `operations` | Total AST nodes, longest path including the root, and nodes excluding constants and property reads. These distinguish simple from nested expressions. |
| `constants`, `max_literal` | Number of numeric literals and largest absolute literal, or zero when absent. They describe dependence on fixed parameters. |
| `integer_literals`, `short_literals` | Counts of integral literals and literals within 10⁻¹⁰ of a two-decimal value. Integers also count as short. These help distinguish small, regular adjustments from precise fitted values. |
| `add`, `subtract`, `multiply`, `divide` | Counts by operator. They distinguish offsets, scaling, ratios and combinations. |
| `branches` | Number of IF nodes. The current search grammar produces no branches. |
| `move`, `set_position`, `rotate` | Root instruction indicators distinguish relative movement, absolute position and angular changes from dimension assignments. |
| `read_height`, `read_width`, `read_depth`, `read_x`, `read_z`, `read_rotation` | Counts of reads from each property, including untouched coordinate passthroughs. They expose which building values enter each tree. |

## Evidence · 21 columns

One task shares these statistics across all candidates. Span means maximum minus minimum. A spread up to 10⁻⁶ counts as fixed. Ratios omit input magnitudes at or below 10⁻⁶ to avoid division by zero and unstable near-zero values. A proportional relationship needs a defined ratio, a fixed ratio spread and near-zero responses for omitted inputs. Statistics across changed X and Z axes are averaged, except the per-field indicators and input spans.

| Columns | Definition and purpose |
| --- | --- |
| `examples` | Example count distinguishes sparse and repeated evidence. |
| `changed_height`, `changed_width`, `changed_depth`, `changed_x`, `changed_z`, `changed_rotation` | Each flag indicates a field edited at least once. These locate the observed transformation. |
| `span_height`, `span_width`, `span_depth`, `span_x`, `span_z`, `span_rotation` | Input span of each field measures how much the evidence varies along that dimension. |
| `output_span`, `fixed_output` | Spread and approximate constancy of final values indicate potential absolute assignments. |
| `delta_mean`, `delta_span`, `fixed_delta` | Mean signed change, spread of changes and approximate constancy identify repeated shifts. |
| `ratio_mean`, `ratio_coverage`, `fixed_ratio` | Mean final-to-initial ratio (zero if undefined), fraction of defined ratios and proportionality flag identify repeated scaling. |

## Links between syntax and evidence · 19 columns

A response is the observed change for MOVE and relative ROTATE. It is the final value for assignments, including the enumerator's absolute angle encoding `ROTATE(expression − rotation)`. The source is the first property in the numeric expression, on its left branch for binary arithmetic. An affine expression reads the source inside the nested multiplication. The extractor caches summaries for each observed axis and possible source. It averages the following columns across changed axes only. Inapplicable signals are zero.

| Columns | Definition and purpose |
| --- | --- |
| `direct_literal`, `direct_read`, `read_pair`, `affine` | Flags distinguish a literal, a direct property read, an arithmetic combination with a second property, and a nested scale plus offset in the search grammar. |
| `same_field`, `varying_source` | Indicate that the source is the edited field and that its span exceeds 10⁻⁶ respectively. They distinguish self-updates from dependencies on other fields and expose limited variation. |
| `output_correlation`, `delta_correlation`, `response_correlation` | Signed Pearson correlation of the source with final values, deltas and the instruction's response. Constant or numerically degenerate samples receive zero. These expose linear associations and their direction. |
| `equals_output`, `equals_delta`, `equals_response` | Indicate agreement of the source column with final values, changes or the response across every example within 10⁻⁶. Useful for assignments from another property and movement by a dimension. |
| `fixed_offset`, `fixed_factor` | Approximate constancy of response minus source and proportionality of response to source. These link a reference to shift and scaling families. |
| `literal_level` | Flags a direct literal within 10⁻⁶ of the mean response. Useful for fixed assignments and constant movement. |
| `literal_offset`, `literal_factor` | Agreement of a signed offset or scale literal with the mean source-to-response difference or ratio within 10⁻⁶. Division uses the reciprocal of a nonzero divisor above 10⁻¹² in magnitude. These check parameter plausibility in aggregate. |
| `pair_mean`, `pair_span` | Compare the second property's mean and span with the first source's offset profile (sign-adjusted mean for subtraction), response/source profile for multiplication or source/response profile for division. These summarize compatibility between two references. |

Example order can differ while the mean and span agree. [The feature tests](../../../tests/test_ml_features.py) include a pair whose aggregate statistics agree even though the program produces a wrong output. Features never execute a candidate, reconstruct predicted building states or make a correctness decision.
