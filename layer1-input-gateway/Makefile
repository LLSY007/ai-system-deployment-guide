.PHONY: test redteam bench lint-syntax demo demo-host ci clean

test:
	python3 -m unittest discover -s tests -v

redteam:
	python3 -m unittest tests/test_redteam_adversarial.py -v

bench:
	python3 -m benchmarks.run_optimization_bench

lint-syntax:
	python3 -m compileall -q fde_gateway tests benchmarks examples

demo:
	python3 -m examples.quickstart_offline

demo-host:
	python3 -m examples.simulate_host_app_agent_cli

ci: lint-syntax test bench demo demo-host

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	rm -rf .fde_workspace build dist *.egg-info
