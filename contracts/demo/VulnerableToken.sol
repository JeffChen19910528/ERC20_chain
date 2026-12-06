// SPDX-License-Identifier: MIT
pragma solidity 0.8.26;

import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";

/// @notice INTENTIONALLY VULNERABLE - teaching material only.
/// Deployed solely by `python python/deploy.py --demo`, for
/// python/demo_race_condition.py. Never use it for anything of value.
contract VulnerableToken is ERC20 {
    constructor() ERC20("VulnerableToken", "VULN") {
        _mint(msg.sender, 1000 * 10 ** decimals());
    }

    /// @dev Anyone can move anyone's balance: no allowance check at all.
    function unsafeTransferFrom(address sender, address recipient, uint256 amount) external returns (bool) {
        _transfer(sender, recipient, amount);
        return true;
    }
}
